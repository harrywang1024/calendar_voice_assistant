# speech/tts.py
from gtts import gTTS
from io import BytesIO


def synthesize_speech(text, output_path="static/tts_output.mp3"):
    from openai import OpenAI
    client = OpenAI()

    speech = client.audio.speech.create(
        model="gpt-4o-mini-tts",
        voice="alloy",
        input=text
    )

    speech.stream_to_file(output_path)
    return output_path