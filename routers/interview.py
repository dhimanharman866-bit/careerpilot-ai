from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.database import get_db

from app.models.resume_analysis import ResumeAnalysis
from app.models.Interview_session import InterviewSession
from app.models.interview_question import InterviewQuestion
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.ai.video_processor import transcribe_upload
from app.schemas.question_generator import QuesyionGenerationRequest
from app.schemas.interview_answer import AnswerSubmissionRequest
from app.ai.question_generator import generate_questions
from app.models.interview_answers import InterviewAnswer
from app.ai.answer_evaluator import evaluate_answer
from app.ai.interview_summary import generate_interview_summary
from app.utils.interview import determine_difficulty

from fastapi import UploadFile, File
router = APIRouter(
    prefix="/interview",
    tags=['Interview']
)

@router.post("/generate-question/{analysis_id}")
def generate_interview_questions(analysis_id:int,request:QuesyionGenerationRequest,current_user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    from app.models.resume import Resume

    # SECURITY: verify the analysis belongs to a resume owned by current_user
    analysis = (
        db.query(ResumeAnalysis)
        .join(Resume, ResumeAnalysis.resume_id == Resume.id)
        .filter(
            ResumeAnalysis.id == analysis_id,
            Resume.user_id == current_user.id
        )
        .first()
    )

    if analysis is None:
        raise HTTPException(
            status_code=404,
            detail="analysis Not Found"
        )
    session=InterviewSession(
        user_id=current_user.id,
        analysis_id=analysis.id,
        target_role=request.target_role
    )


    difficulty="medium"
    questions=generate_questions(
        skills=analysis.skills,
        projects=analysis.projects,
        target_role=request.target_role,
        difficulty=difficulty
    )
    db.add(session)
    db.flush()
    if request.adaptive:
        first_question=questions["questions"][0]
        question=InterviewQuestion(
            session_id=session.id,
            question=first_question["question"],
            difficulty="medium"
        )
        db.add(question)
    else:
        for q in questions["questions"]:
            question = InterviewQuestion(
              session_id=session.id,
              question=q["question"],
              difficulty=q["difficulty"] 
            )
            db.add(question)
    
    if request.adaptive:
        db.commit()
        db.refresh(question)

        return{
            "session_id":session.id,
            "question_id":question.id,
            "question":question.question,
            "difficulty":question.difficulty
        }
    db.commit()

    return {
        "session_id":session.id,
        "questions":questions
    }


def unanswered_question(db, user, question_id):
    question = (db.query(InterviewQuestion)
                .join(InterviewSession)
                .filter(InterviewQuestion.id == question_id,
                        InterviewSession.user_id == user.id).first())
    if question is None:
        raise HTTPException(404, "Question not found")
    if question.answers:
        raise HTTPException(409, "Question already answered")
    return question


def save_answer(db, question, text, adaptive=False):
    evaluation = evaluate_answer(question=question.question, answer=text)
    answer = InterviewAnswer(question_id=question.id, answer=text,
                             score=evaluation["score"], feedback=evaluation["feedback"])
    if adaptive:
        session = question.session
        analysis = db.get(ResumeAnalysis, session.analysis_id)
        difficulty = determine_difficulty(answer.score)
        generated = generate_questions(skills=analysis.skills, projects=analysis.projects,
                                       target_role=session.target_role, difficulty=difficulty)
        followup = InterviewQuestion(session_id=session.id, difficulty=difficulty,
                                     question=generated["questions"][0]["question"])
        db.add(followup)
    db.add(answer)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if question.answers:
            raise HTTPException(409, "Question already answered")
        raise
    result = {**evaluation, "answer_id": answer.id}
    if adaptive:
        result.update(next_question_id=followup.id, next_question=followup.question,
                      difficulty=difficulty)
    return result


@router.post("/answer")
def submit_answer(request: AnswerSubmissionRequest, current_user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    question = unanswered_question(db, current_user, request.question_id)
    return save_answer(db, question, request.answer)


@router.get("/report/{session_id}")
def get_interview_report(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    session = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id)
        .first()
    )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Interview session not found"
        )

    if session.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized"
        )

    questions = (
        db.query(InterviewQuestion)
        .filter(InterviewQuestion.session_id == session.id)
        .all()
    )

    question_ids = [question.id for question in questions]

    answers = (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.question_id.in_(question_ids))
        .all()
    )

    answer_map = {
        answer.question_id: answer
        for answer in answers
    }

    question_feedback = []
    scores = []

    # Merge each question with its evaluated answer
    for question in questions:
        answer = answer_map.get(question.id)

        if answer is None:
            continue

        question_feedback.append({
            "question": question.question,
            "difficulty": question.difficulty,
            "user_answer": answer.answer,
            "score": answer.score,
            "feedback": answer.feedback
            })

        scores.append(answer.score)

    overall_score = (
        sum(scores) / len(scores)
        if scores else 0
    )

    overall_feedback = generate_interview_summary(
        qa_data=question_feedback,
        average_score=overall_score
    )

    return {
        "session_id": session.id,
        "target_role": session.target_role,
        "overall_score": overall_score,
        "overall_feedback": overall_feedback,
        "question_feedback": question_feedback
    }

@router.get("/history")
def get_interview_history(current_user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    sessions=db.query(InterviewSession).filter(InterviewSession.user_id==current_user.id).order_by(InterviewSession.created_at.desc()).all()
    history=[]
    for session in sessions:
        questions=db.query(InterviewQuestion).filter(InterviewQuestion.session_id==session.id).all()

        score=[]
        for question in questions:
            answer=db.query(InterviewAnswer).filter(InterviewAnswer.question_id==question.id).first()

            if answer:
                score.append(answer.score)
        average_score = (
            sum(score) / len(score)
            if score
            else 0
        )
        history.append(
            {
                "session_id": session.id,
                "target_role": session.target_role,
                "created_at": session.created_at,
                "average_score": round(average_score,1)
            }
        )
    return{
        "history":history
        }


@router.delete("/session/{session_id}", status_code=204)
def delete_session(session_id: int, current_user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    session = db.query(InterviewSession).filter_by(id=session_id, user_id=current_user.id).first()
    if not session:
        raise HTTPException(404, "Interview session not found")
    for question in session.question:
        for answer in question.answers:
            db.delete(answer)
        db.delete(question)
    db.delete(session)
    db.commit()


@router.post("/adaptive-answer")
def adaptive_answer(request: AnswerSubmissionRequest, current_user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    question = unanswered_question(db, current_user, request.question_id)
    return save_answer(db, question, request.answer, adaptive=True)


def recorded_answer(db, user, question_id, upload, video=False):
    question = unanswered_question(db, user, question_id)
    transcript = transcribe_upload(upload, video)
    result = save_answer(db, question, transcript, adaptive=True)
    return {**result, "transcript": transcript, "current_question": question.question}


@router.post("/adaptive-voice-answer")
def adaptive_voice_answer(question_id: int, audio_file: UploadFile = File(...),
                          current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return recorded_answer(db, current_user, question_id, audio_file)


@router.post("/adaptive-video-answer")
def adaptive_video_answer(question_id: int, video_file: UploadFile = File(...),
                          current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return recorded_answer(db, current_user, question_id, video_file, video=True)


@router.get("/session/{session_id}")
def get_interview_session(
    session_id:int,
    db:Session=Depends(get_db),
    current_user:User=Depends(get_current_user)
):
    session=(db.query(InterviewSession).filter(InterviewSession.id==session_id,InterviewSession.user_id==current_user.id).first())
    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Interview Session Not Found"
        )
    questions = (db.query(InterviewQuestion).filter(
        InterviewQuestion.session_id == session.id
        )
    .order_by(InterviewQuestion.id).all()
    )
    return {
        "session_id": session.id,
        "target_role": session.target_role,
        "questions": [
            {
                "id": q.id,
                "answered": bool(q.answers),
                "question": q.question,
                "difficulty": q.difficulty
            }
            for q in questions
        ]
    }
