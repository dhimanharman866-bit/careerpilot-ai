"""Run in an isolated process with python -m unittest discover -s tests."""
import os
import tempfile
import unittest
import wave
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

files = tempfile.TemporaryDirectory()
os.environ.update(DATABASE_URL="sqlite:///" + Path(files.name, "test.db").as_posix(),
                  EMAIL_VERIFICATION="0", SECRET_KEY="test-only", GROQ_API_KEY="fake", FRONTEND_URL="https://test.example")

from app.main import app, engine, Base
from app.database.database import SessionLocal
from app.dependencies.limits import _windows
from app.models.user import User
from app.models.Interview_session import InterviewSession
from app.models.interview_question import InterviewQuestion
from app.models.resume_analysis import ResumeAnalysis
from app.models.interview_answers import InterviewAnswer
from app.utils.jwt import create_access_token, password_version

if engine.url.database != Path(files.name, "test.db").as_posix():
    raise RuntimeError("Tests require their own temporary database")

client = TestClient(app)
owner = {"Authorization": "Bearer " + create_access_token({"sub": "1", "version": password_version("unused")})}
other = {"Authorization": "Bearer " + create_access_token({"sub": "2", "version": password_version("unused")})}
payload = {"question_id": 1, "answer": "my answer"}
grade = dict(score=8, feedback="ok", strengths=[], improvements=[])


def tearDownModule():
    engine.dispose()
    files.cleanup()


class Security(unittest.TestCase):
    def setUp(self):
        _windows.clear()
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            db.add_all([User(id=1, username="a", email="a@test.net", password="unused"),
                        User(id=2, username="b", email="b@test.net", password="unused"), InterviewSession(id=1, user_id=1, analysis_id=1),
                        InterviewQuestion(id=1, session_id=1, question="Test?"),
                        ResumeAnalysis(id=1, skills=[], projects=[])])
            db.commit()

    def test_parse_job(self):
        text = "Senior Backend Engineer\nRequired: Python, Postgres\nPreferred: AWS\nResponsibilities:\nBuild REST APIs"
        with patch("app.ai.job_parser.ChatGroq") as provider:
            response = client.post("/jobs/parse", headers=owner, json={"description": text})
            provider.assert_not_called()
            job = response.json()["requirements"]
            self.assertEqual(job["title"], "Senior Backend Engineer")
            self.assertEqual(job["preferred"], ["AWS"])
            self.assertIn("Python", job["required"])
            self.assertNotIn("REST APIs", job["required"])
            self.assertEqual(job["responsibilities"], ["Build REST APIs"])
            provider.return_value.invoke.return_value = '{"required":["Invented"]}'
            payload = {"description": text, "consent_to_groq": True}
            self.assertEqual(client.post("/jobs/parse", headers=owner, json=payload).json()["source"], "local_fallback")
            provider.return_value.invoke.return_value = '{"required":["Python"]}'
            self.assertEqual(client.post("/jobs/parse", headers=owner, json=payload).json()["source"], "groq")

    def test_alignment(self):
        from app.models.resume import Resume
        with SessionLocal() as db:
            db.add(Resume(user_id=1, filename="first.pdf",
                          resume_text="Skills: Postgres, MySQL, JavaScript\nExperience: 3 years of Python\nProjects: Developed RESTful web services"))
            db.commit()
        body = {"description": "Postgres PostgreSQL Java SQLite 4 years of Python Build REST APIs",
                "requirements": {"required": ["PostgreSQL", "Postgres", "Java"], "preferred": ["SQLite"],
                                 "experience": ["4 years of Python"], "responsibilities": ["Build REST APIs"]}}
        self.assertEqual(client.post("/jobs/match", json=body).status_code, 401)
        self.assertEqual(client.post("/jobs/match", headers=other, json=body).status_code, 404)
        import numpy as np
        with patch("app.utils.alignment.similarities", return_value=np.array([[0.1, 0.6]])):
            report = client.post("/jobs/match", headers=owner, json=body).json()
        self.assertEqual([row["status"] for row in report["evidence"]],
                         ["explicit", "missing", "related", "partial", "semantic"])
        self.assertAlmostEqual(report["score"], 58.3)
        with patch("app.utils.alignment.similarities", return_value=None):
            self.assertTrue(client.post("/jobs/match", headers=owner, json=body).json()["fallback"])
        body["requirements"]["required"] = ["Fake Skill"]
        self.assertEqual(client.post("/jobs/match", headers=owner, json=body).status_code, 422)

    def test_scoring_boundaries(self):
        from app.schemas.matching import Requirements
        from app.utils.alignment import evaluate
        from app.ai.job_parser import local_job
        job = local_job("Backend Developer\nRequired: Python and Python\nPreferred: Python")
        self.assertEqual(job.preferred, [])
        self.assertEqual(evaluate(job, "No Python experience")["score"], 0)
        self.assertEqual(evaluate(job, "Skills: Python")["score"], 100)
        self.assertIsNone(evaluate(Requirements(), "SQL")["score"])
        job = Requirements(experience=["4 years of Python"], education=["Bachelor degree in CS"])
        result = evaluate(job, "Experience: 6 years of Java\nEducation: B.Tech")
        self.assertEqual([item["status"] for item in result["evidence"]], ["unknown", "degree"])

    def test_job_match(self):
        from app.models.resume import Resume
        with SessionLocal() as db:
            db.add_all([
                Resume(user_id=1, filename="old.pdf", resume_text="Java Docker"),
                Resume(user_id=1, filename="latest.pdf", resume_text="JavaScript, Postgres and C++"),
                Resume(user_id=2, filename="private.pdf", resume_text="Docker and Java"),
            ])
            db.commit()
        response = client.post("/resume/job-match", headers=owner, json={
            "description": "Java, PostgreSQL, Postgres, Docker, C++, Splunk",
            "extra_skills": ["Splunk", "splunk", "Postgres", "Unused"],
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["filename"], "latest.pdf")
        self.assertEqual(data["coverage"], 40)
        self.assertEqual({s["skill"] for s in data["skills"] if s["resume_excerpt"]},
                         {"PostgreSQL", "C++"})
        self.assertNotIn("private.pdf", response.text)
        empty = client.post("/resume/job-match", headers=owner, json={"description": "Barista"})
        self.assertIsNone(empty.json()["coverage"])
        node = client.post("/resume/job-match", headers=owner, json={"description": "Node.js"})
        self.assertEqual(node.json()["coverage"], 0)
        self.assertEqual(len(node.json()["skills"]), 1)

    def test_job_match_limits(self):
        path = "/resume/job-match"
        valid = {"description": "Python"}
        self.assertEqual(client.post(path, json=valid).status_code, 401)
        self.assertEqual(client.post(path, headers=owner, json=valid).status_code, 404)
        for invalid in [{"description": " "}, {"description": "x"*15001},
                        {**valid, "user_id": 2}, {**valid, "extra_skills": ["x"]*21}]:
            self.assertEqual(client.post(path, headers=owner, json=invalid).status_code, 422)

    def test_ownership(self):
        with patch("routers.interview.transcribe_upload") as transcribe, patch("routers.interview.evaluate_answer") as evaluate:
            for path in ["answer", "adaptive-answer"]:
                self.assertEqual(client.post("/interview/"+path, headers=other, json=payload).status_code, 404)
            for mode, field in [("video", "video_file"), ("voice", "audio_file")]:
                response = client.post(f"/interview/adaptive-{mode}-answer?question_id=1",
                                       headers=other, files={field: ("a", b"x")})
                self.assertEqual(response.status_code, 404)
            transcribe.assert_not_called()
            evaluate.assert_not_called()

    def test_grading_and_delete(self):
        with patch("app.ai.answer_evaluator.chain") as provider:
            provider.invoke.return_value = grade
            self.assertEqual(client.post("/interview/answer", headers=owner, json=payload).status_code, 200)
            self.assertEqual(client.post("/interview/answer", headers=owner, json=payload).status_code, 409)
            provider.invoke.assert_called_once_with({"question": "Test?", "answer": "my answer"})
        self.assertEqual(client.delete("/interview/session/1", headers=other).status_code, 404)
        self.assertEqual(client.delete("/interview/session/1", headers=owner).status_code, 204)
        with SessionLocal() as db:
            self.assertFalse(db.query(InterviewAnswer).count())
            self.assertFalse(db.query(InterviewQuestion).count())

    def test_ai_failure_is_atomic(self):
        with patch("app.ai.answer_evaluator.chain") as evaluator, patch("app.ai.question_generator.chain") as generator:
            evaluator.invoke.side_effect = [dict(grade, score=11), grade]
            generator.invoke.return_value = {"questions": []}
            for _ in range(2):
                response = client.post("/interview/adaptive-answer", headers=owner, json=payload)
                self.assertEqual(response.status_code, 502)
        with SessionLocal() as db:
            self.assertEqual(db.query(InterviewAnswer).count(), 0)

    def test_media(self):
        data = BytesIO()
        with wave.open(data, "wb") as stream:
            stream.setparams((1, 2, 16000, 0, "NONE", ""))
            stream.writeframes(bytes(32000))
        upload = {"audio_file": ("../../fake.wav", data.getvalue())}
        path = "/voice/transcribe"
        self.assertEqual(client.post(path, files=upload).status_code, 401)
        with patch("app.ai.video_processor.transcribe_audio", return_value="hello") as provider:
            response = client.post(path, headers=owner, files=upload)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertFalse(Path(provider.call_args.args[0]).exists())
            for size in (10, 12):
                response = client.post(path, headers=owner, files={"audio_file": ("a", bytes(size*1048576+1))})
                self.assertEqual(response.status_code, 413)
            provider.assert_called_once()

    def test_registration(self):
        account = {"email": "demo@example.com", "username": "demo", "password": "short"}
        response = client.post("/register", json=account)
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("short", response.text)
        account["password"] = "long-enough"
        self.assertEqual(client.post("/register", json=account).status_code, 200)
        result = client.post("/login", data={"username": account["email"], "password": account["password"]})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(client.get("/me", headers={"Authorization": "Bearer " + result.json()["access_token"]}).status_code, 200)

    def test_adaptive_success(self):
        with patch("app.ai.answer_evaluator.chain") as evaluator, patch("app.ai.question_generator.chain") as generator:
            evaluator.invoke.return_value = grade
            generator.invoke.return_value = {"questions": [{"question": "Next?", "difficulty": "Hard"}]}
            response = client.post("/interview/adaptive-answer", headers=owner, json=payload)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["difficulty"], "hard")
            questions = client.get("/interview/session/1", headers=owner).json()["questions"]
            self.assertEqual([q["answered"] for q in questions], [True, False])

    def test_login_limits(self):
        with patch("routers.user.verify_password", return_value=False):
            for i in range(6):
                response = client.post("/login", data={"username": "missing", "password": "bad"})
                self.assertEqual(response.status_code, 401 if i < 5 else 429)

    @patch.dict(os.environ, EMAIL_VERIFICATION="1")
    @patch("routers.recovery.deliver")
    def test_recovery(self, deliver):
        response = client.post("/account/code", json={"email": "a@test.net"})
        self.assertEqual(response.status_code, 202)
        change = {"code": deliver.call_args.args[1], "password": "new-password"}
        self.assertEqual(client.post("/account/password", json=change).status_code, 204)
        self.assertEqual(client.post("/account/password", json=change).status_code, 400)
        self.assertEqual(client.get("/me", headers=owner).status_code, 401)
        login = client.post("/login", data={"username": "a@test.net", "password": "new-password"})
        self.assertEqual(login.status_code, 200)
        self.assertEqual(client.get("/me", headers={"Authorization": "Bearer " + login.json()["access_token"]}).status_code, 200)

    def test_cors(self):
        for origin in ("https://careerpilot-ai-ashen-six.vercel.app", "https://test.example",
                       "https://unknown.vercel.app"):
            with self.subTest(origin=origin):
                preflight = client.options("/login", headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type,authorization",
                })
                actual = client.get("/", headers={"Origin": origin})
                allowed = origin != "https://unknown.vercel.app"
                self.assertEqual(preflight.status_code, 200 if allowed else 400)
                for response in (preflight, actual):
                    self.assertEqual(response.headers.get("access-control-allow-origin"),
                                     origin if allowed else None)

    def test_migration(self):
        config = Config("alembic.ini")
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE interview_answers"))
            conn.execute(text("CREATE TABLE interview_answers (question_id INTEGER)"))
            conn.execute(text("INSERT INTO interview_answers VALUES (1), (1)"))
        with self.assertRaisesRegex(RuntimeError, "duplicate"):
            command.upgrade(config, "head")
        with engine.begin() as conn:
            self.assertEqual(conn.scalar(text("SELECT count(*) FROM interview_answers")), 2)
            conn.execute(text("UPDATE interview_answers SET question_id = rowid"))
        command.upgrade(config, "head")
        with self.assertRaises(IntegrityError), engine.begin() as conn:
            conn.execute(text("INSERT INTO interview_answers VALUES (1)"))
