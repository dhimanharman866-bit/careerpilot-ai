from fastapi import APIRouter, Depends, UploadFile

from app.ai.video_processor import transcribe_upload
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/voice", tags=["voice interview"])


@router.post("/transcribe", dependencies=[Depends(get_current_user)])
def transcribe(audio_file: UploadFile):
    return {"transcript": transcribe_upload(audio_file)}
