"""Offline tests for tools/voicestudio_client.py (no VoiceStudio backend needed)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voicestudio_client import VoiceStudioClient, split_text  # noqa: E402


class SplitTextTest(unittest.TestCase):
    def test_short_text_is_one_chunk(self):
        self.assertEqual(list(split_text("สวัสดีครับ")), ["สวัสดีครับ"])

    def test_long_line_without_spaces_is_cut(self):
        chunks = list(split_text("ก" * 4000, max_chars=1500))
        self.assertEqual([len(c) for c in chunks], [1500, 1500, 1000])

    def test_chunks_stay_under_limit_and_keep_text(self):
        paras = [f"ย่อหน้าที่ {i} " + "ข้อความ " * 30 for i in range(40)]
        chunks = list(split_text("\n\n".join(paras), max_chars=500))
        self.assertTrue(all(len(c) <= 500 for c in chunks))
        joined = " ".join(chunks).split()
        self.assertEqual(joined, " ".join(paras).split())

    def test_blank_text_gives_no_chunks(self):
        self.assertEqual(list(split_text("\n\n  \n")), [])


class ClientTest(unittest.TestCase):
    def test_host_root(self):
        client = VoiceStudioClient(base_url="http://localhost:3900/v1/")
        self.assertEqual(client._host_root(), "http://localhost:3900")

    def test_api_key_sets_header(self):
        client = VoiceStudioClient(api_key="dummy")
        self.assertEqual(client.session.headers["Authorization"], "Bearer dummy")

    def test_empty_text_rejected(self):
        with self.assertRaises(ValueError):
            VoiceStudioClient().text_to_speech("   ", "out.wav")


if __name__ == "__main__":
    unittest.main()
