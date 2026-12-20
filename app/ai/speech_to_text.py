import os 
from groq import Groq, GroqError
from fastapi import HTTPException
from dotenv import load_dotenv
load_dotenv()
client=Groq(timeout=45, max_retries=1, api_key=os.getenv("GROQ_API_KEY"))

def transcribe_audio(file_path:str):
    try:
        return _transcribe(file_path)
    except GroqError:
        raise HTTPException(502, "Transcription unavailable. Please retry.") from None


def _transcribe(file_path):
    with open(file_path,"rb") as audio_file:
        transcription=(client.audio.transcriptions.create(
            file=audio_file,
            model="whisper-large-v3"
        ))
    return transcription.text