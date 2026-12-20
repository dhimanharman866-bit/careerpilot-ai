import subprocess
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

import imageio_ffmpeg
from fastapi import HTTPException, UploadFile

from app.ai.speech_to_text import transcribe_audio


def transcribe_upload(upload: UploadFile, video=False):
    limit = (50 if video else 10) * 1024 * 1024
    with TemporaryDirectory() as directory:
        source = Path(directory) / "recording"
        audio = Path(directory) / "speech.wav"
        with source.open("wb") as output:
            while chunk := upload.file.read(65536):
                if output.tell() + len(chunk) > limit:
                    raise HTTPException(413, "Recording too large")
                output.write(chunk)
        # Force local media demuxers and decode only one bounded audio stream.
        try:
            subprocess.run([
                imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-protocol_whitelist", "file",
                "-format_whitelist", "matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,wav,mp3,ogg",
                "-i", str(source), "-map", "0:a:0", "-t", "181", "-ar", "16000",
                "-ac", "1", "-c:a", "pcm_s16le", str(audio)
            ], check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise HTTPException(422, "Recording took too long to process")
        except subprocess.CalledProcessError:
            raise HTTPException(422, "Invalid recording or missing audio")
        with wave.open(str(audio)) as stream:
            if not 0 < stream.getnframes() <= 180 * 16000:
                raise HTTPException(422, "Record up to three minutes of audio")
        transcript = transcribe_audio(str(audio)).strip()
        if not transcript or len(transcript) > 12000:
            raise HTTPException(422, "Please record a clear, shorter answer")
        return transcript
