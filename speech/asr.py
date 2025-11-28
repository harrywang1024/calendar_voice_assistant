# speech/asr.py
import os
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def transcribe_audio(file_path: str) -> str:
    """
    使用 OpenAI Whisper 模型做中文语音识别
    """
    print("开始语音识别...")
    with open(file_path, "rb") as f:
        transcript = client.audio.transcriptions.create(
            model="gpt-4o-transcribe",  # Whisper 2
            file=f,
            response_format="json"
        )
    text = transcript.text
    print("识别结果：", text)
    return text
