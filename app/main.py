import os
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.dependencies.limits import RequestLimits
from app.database.database import engine,Base
from app.models.user import User
from routers.recovery import router as recovery_router, enabled
from routers.jobs import router as jobs_router
from routers.user import router as user_router
from app.models.resume import Resume
from routers.resume import router as upload_resume
from app.models.resume_analysis import ResumeAnalysis
from routers.interview import router as interview_router
from app.models.Interview_session import InterviewSession
from app.models.interview_question import InterviewQuestion
from app.models.interview_answers import InterviewAnswer
from routers.placement import router as placement_router
from routers.voice import router as transcribe_router
from fastapi.middleware.cors import CORSMiddleware
from routers.dashboard import router as Dashboard_router
from dotenv import load_dotenv

load_dotenv()

Base.metadata.create_all(bind=engine)

app = FastAPI()
app.add_middleware(RequestLimits)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Never reflect passwords, recovery codes or resume text in validation errors.
    return JSONResponse({"detail": "Invalid request. Check the required fields and their lengths."},
                        status_code=422)


# Keep the stable deployment available alongside additional configured origins.
allowed_origins = {"https://careerpilot-ai-ashen-six.vercel.app"}
for url in os.getenv("FRONTEND_URL", "http://localhost:5173").split(","):
    origin = url.strip().rstrip("/")
    if origin.startswith(("https://", "http://")):
        allowed_origins.add(origin)


app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

if enabled() and not all(os.getenv(name) for name in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM")):
    raise RuntimeError("Configure SMTP before enabling email verification")
app.include_router(recovery_router)
app.include_router(user_router)
app.include_router(jobs_router)
app.include_router(upload_resume)
app.include_router(interview_router)
app.include_router(placement_router)
app.include_router(transcribe_router)
app.include_router(Dashboard_router)
@app.get("/")
def root():
    return {
        "message":"AI Interview Copilot backend running"
    }
