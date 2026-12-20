from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.job_parser import grounded, parse_job
from app.database.database import get_db
from app.dependencies.auth import get_current_user
from app.models.resume import Resume
from app.models.user import User
from app.schemas.matching import MatchRequest, ParseRequest
from app.utils.alignment import evaluate

router = APIRouter(prefix="/jobs", tags=["Job alignment"])


@router.post("/parse")
def parse(body: ParseRequest, user: User = Depends(get_current_user)):
    job, source = parse_job(body.description, body.consent_to_groq)
    return {"requirements": job, "source": source}


@router.post("/match")
def match(body: MatchRequest, user: User = Depends(get_current_user),
          db: Session = Depends(get_db)):
    if not grounded(body.requirements, body.description):
        raise HTTPException(422, "Use wording from the posting for every requirement.")
    resume = db.query(Resume).filter_by(user_id=user.id).order_by(Resume.id.desc()).first()
    if not resume or not (resume.resume_text or "").strip():
        raise HTTPException(404, "Upload a readable resume first.")
    filename, text = resume.filename, resume.resume_text
    db.close()
    return {"filename": filename, **evaluate(body.requirements, text)}
