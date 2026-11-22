# VoiceStudio Client

Python client สำหรับ [VoiceStudio](https://github.com/debpalash/VoiceStudio) ที่รันบนเครื่องคุณ ใช้ API แบบ OpenAI ที่ `http://localhost:3900/v1` แปลงข้อความไทยเป็นเสียง (TTS) และถอดเสียงเป็นข้อความ (STT)

## ติดตั้ง

```bash
pip install -r requirements.txt
```

## วิธีใช้

```bash
python3 voicestudio_client.py check                                    # เช็กว่า VoiceStudio เปิดอยู่
python3 voicestudio_client.py tts "สวัสดีครับ" -o hello.wav             # ข้อความ → เสียง
python3 voicestudio_client.py tts-file article.txt -o article.mp3 --format mp3   # ไฟล์ยาว (ตัดเป็นช่วงให้อัตโนมัติ)
python3 voicestudio_client.py stt recording.wav                        # เสียง → ข้อความ (ภาษาไทย)
```

ใช้เป็นไลบรารีใน Python ก็ได้:

```python
from voicestudio_client import VoiceStudioClient

client = VoiceStudioClient()
client.text_to_speech("สวัสดีครับ", "hello.wav")
print(client.speech_to_text("hello.wav"))
```

## ตั้งค่า

| ตัวแปร | ค่าเริ่มต้น | หมายเหตุ |
|---|---|---|
| `VOICESTUDIO_BASE_URL` | `http://localhost:3900/v1` | เปลี่ยนถ้า backend อยู่เครื่องอื่น |
| `VOICESTUDIO_API_KEY` | (ว่าง) | ใช้เมื่อ backend ต้องการ key เท่านั้น |
| `VOICESTUDIO_MODEL` | `tts-1` | ตรวจชื่อจริงที่ `http://localhost:3900/docs` |
| `VOICESTUDIO_VOICE` | `alloy` | ตรวจชื่อจริงที่ `http://localhost:3900/docs` |

## ทดสอบ

```bash
python3 -m unittest discover -s tests -v
```

test ไม่ต้องเปิด VoiceStudio และไม่ต้องต่อเน็ต
