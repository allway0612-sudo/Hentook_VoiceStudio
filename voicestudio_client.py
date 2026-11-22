#!/usr/bin/env python3
"""
voicestudio_client.py - Python client for the VoiceStudio local backend.

VoiceStudio (https://github.com/debpalash/VoiceStudio) runs a local FastAPI
backend that exposes an OpenAI-compatible audio API, by default at:

    http://localhost:3900/v1

Interactive API docs are served at http://localhost:3900/docs

Install:
    pip install requests

Examples:
    python voicestudio_client.py check
    python voicestudio_client.py tts "สวัสดีครับ วันนี้อากาศดีมาก" -o hello.wav
    python voicestudio_client.py tts-file article.txt -o article.mp3 --format mp3
    python voicestudio_client.py stt recording.wav

Environment variables (optional):
    VOICESTUDIO_BASE_URL   default http://localhost:3900/v1
                           (set this to the remote machine if the backend runs elsewhere)
    VOICESTUDIO_API_KEY    not needed on localhost; only if your backend requires one
    VOICESTUDIO_MODEL      TTS/STT model name   (default "tts-1" - verify in /docs)
    VOICESTUDIO_VOICE      voice name/ID        (default "alloy"  - verify in /docs)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import requests

BASE_URL = os.getenv("VOICESTUDIO_BASE_URL", "http://localhost:3900/v1").rstrip("/")
API_KEY = os.getenv("VOICESTUDIO_API_KEY", "")
DEFAULT_MODEL = os.getenv("VOICESTUDIO_MODEL", "tts-1")
DEFAULT_VOICE = os.getenv("VOICESTUDIO_VOICE", "alloy")
TIMEOUT = 600  # local voice generation can be slow on CPU, so allow a long timeout


class VoiceStudioError(RuntimeError):
    """Raised when the VoiceStudio backend returns an error or cannot be reached."""


class VoiceStudioClient:
    def __init__(self, base_url: str = BASE_URL, api_key: str = API_KEY, timeout: int = TIMEOUT):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        if api_key:
            self.session.headers["Authorization"] = f"Bearer {api_key}"

    # ----- helpers -------------------------------------------------------
    def _host_root(self) -> str:
        """http://localhost:3900/v1 -> http://localhost:3900"""
        parts = urlparse(self.base_url)
        return urlunparse((parts.scheme, parts.netloc, "", "", "", ""))

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = f"{self.base_url}{path}"
        try:
            resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
        except requests.ConnectionError as exc:
            raise VoiceStudioError(
                f"Cannot connect to VoiceStudio at {self.base_url}. "
                "Check that the app/backend is running and the URL/port is correct."
            ) from exc
        except requests.Timeout as exc:
            raise VoiceStudioError(f"Request to {url} timed out after {self.timeout}s.") from exc

        if resp.status_code >= 400:
            # Show the server's message (usually JSON with a "detail" field)
            raise VoiceStudioError(f"HTTP {resp.status_code} from {url}: {resp.text[:500]}")
        return resp

    # ----- public API ----------------------------------------------------
    def check(self) -> bool:
        """Return True if the backend answers. Checks the /docs page on the host."""
        try:
            resp = self.session.get(f"{self._host_root()}/docs", timeout=10)
            ok = resp.status_code == 200
        except requests.RequestException:
            ok = False
        print("VoiceStudio is reachable" if ok else "VoiceStudio is NOT reachable",
              f"({self._host_root()})")
        return ok

    def text_to_speech(
        self,
        text: str,
        out_path: str | Path,
        model: str = DEFAULT_MODEL,
        voice: str = DEFAULT_VOICE,
        response_format: str = "wav",
        speed: float = 1.0,
    ) -> Path:
        """Generate speech from text (Thai and English are supported) and save it as an audio file."""
        if not text.strip():
            raise ValueError("text is empty")
        payload = {
            "model": model,
            "input": text,            # UTF-8 Thai text is sent as-is in the JSON body
            "voice": voice,
            "response_format": response_format,
            "speed": speed,
        }
        resp = self._request("POST", "/audio/speech", json=payload)
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(resp.content)
        return out

    def text_file_to_speech(self, text_file: str | Path, out_path: str | Path, **kwargs) -> Path:
        """Read a UTF-8 text file and convert it to speech. Long texts are split into chunks."""
        text = Path(text_file).read_text(encoding="utf-8")
        chunks = list(split_text(text, max_chars=1500))
        if len(chunks) == 1:
            return self.text_to_speech(chunks[0], out_path, **kwargs)

        # For long texts: generate each chunk and join the raw audio bytes.
        # This is safe for WAV only if the chunks share the same format; for
        # MP3 the concatenated bytes still play in most players.
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("wb") as f:
            for i, chunk in enumerate(chunks, 1):
                print(f"  chunk {i}/{len(chunks)} ({len(chunk)} chars)")
                tmp = self.text_to_speech(chunk, out.with_suffix(f".part{i}"), **kwargs)
                f.write(tmp.read_bytes())
                tmp.unlink()
        return out

    def speech_to_text(self, audio_path: str | Path, model: str = DEFAULT_MODEL, language: str = "th") -> str:
        """Transcribe an audio file (OpenAI-compatible /audio/transcriptions)."""
        path = Path(audio_path)
        if not path.exists():
            raise FileNotFoundError(path)
        with path.open("rb") as f:
            resp = self._request(
                "POST",
                "/audio/transcriptions",
                files={"file": (path.name, f)},
                data={"model": model, "language": language},
            )
        return resp.json().get("text", "")


def split_text(text: str, max_chars: int = 1500):
    """Split text on blank lines/sentences so each piece stays under max_chars."""
    buf = ""
    for para in text.replace("\r\n", "\n").split("\n"):
        para = para.strip()
        if not para:
            continue
        while len(para) > max_chars:             # very long line: cut at a space if possible
            cut = para.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            if buf:
                yield buf
                buf = ""
            yield para[:cut]
            para = para[cut:].strip()
        if len(buf) + len(para) + 1 > max_chars and buf:
            yield buf
            buf = para
        else:
            buf = f"{buf}\n{para}" if buf else para
    if buf:
        yield buf


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="VoiceStudio client")
    parser.add_argument("--base-url", default=BASE_URL, help="default: %(default)s")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check", help="check that VoiceStudio is running")

    p_tts = sub.add_parser("tts", help="text -> speech")
    p_tts.add_argument("text")
    p_tts.add_argument("-o", "--out", default="output.wav")
    p_tts.add_argument("--model", default=DEFAULT_MODEL)
    p_tts.add_argument("--voice", default=DEFAULT_VOICE)
    p_tts.add_argument("--format", default="wav", choices=["wav", "mp3", "flac", "ogg"])
    p_tts.add_argument("--speed", type=float, default=1.0)

    p_file = sub.add_parser("tts-file", help="UTF-8 text file -> speech (auto-chunked)")
    p_file.add_argument("file")
    p_file.add_argument("-o", "--out", default="output.wav")
    p_file.add_argument("--model", default=DEFAULT_MODEL)
    p_file.add_argument("--voice", default=DEFAULT_VOICE)
    p_file.add_argument("--format", default="wav", choices=["wav", "mp3", "flac", "ogg"])
    p_file.add_argument("--speed", type=float, default=1.0)

    p_stt = sub.add_parser("stt", help="audio file -> text")
    p_stt.add_argument("audio")
    p_stt.add_argument("--model", default=DEFAULT_MODEL)
    p_stt.add_argument("--language", default="th")

    args = parser.parse_args(argv)
    client = VoiceStudioClient(base_url=args.base_url)

    try:
        if args.cmd == "check":
            return 0 if client.check() else 1
        if args.cmd == "tts":
            out = client.text_to_speech(args.text, args.out, model=args.model, voice=args.voice,
                                        response_format=args.format, speed=args.speed)
            print(f"saved: {out}")
        elif args.cmd == "tts-file":
            out = client.text_file_to_speech(args.file, args.out, model=args.model, voice=args.voice,
                                             response_format=args.format, speed=args.speed)
            print(f"saved: {out}")
        elif args.cmd == "stt":
            print(client.speech_to_text(args.audio, model=args.model, language=args.language))
    except (VoiceStudioError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
