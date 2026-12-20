"""Optional email verification and password recovery via authenticated SMTP."""
from email.message import EmailMessage
from hashlib import sha256
import logging
import os
import secrets
import smtplib
import ssl
import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import Session

from app.database.database import Base, get_db
from app.dependencies.limits import check_limit
from app.models.user import User
from app.utils.security import hash_password

router = APIRouter()
EMAIL_PATTERN = r"^[a-zA-Z0-9_+.%-]+@[a-zA-Z0-9-]+(?:[.][a-zA-Z0-9-]+)+$"


class Mailbox(Base):
    __tablename__ = "mailboxes"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    verified_email = Column(String)
    digest = Column(String, unique=True)
    expires = Column(Integer)


class Address(BaseModel):
    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)


class PasswordChange(BaseModel):
    code: str = Field(min_length=32, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    password: str = Field(min_length=8, max_length=72)


def enabled():
    return os.getenv("EMAIL_VERIFICATION") == "1"


def deliver(email, code):
    message = EmailMessage()
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = email
    message["Subject"] = "CareerPilot account verification"
    message.set_content(
        "Use this private code within 15 minutes to verify your address and set your password. "
        "If you did not request this, ignore this message. Never share this code.\n\n" + code
    )
    try:
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "465")),
                              timeout=15, context=ssl.create_default_context()) as smtp:
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(message, to_addrs=[email])
    except (OSError, smtplib.SMTPException):
        logging.getLogger(__name__).error("Account email delivery failed")


@router.post("/account/code", status_code=202)
def send_code(address: Address, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if not enabled():
        raise HTTPException(503, "Email recovery is not configured")
    check_limit(("mail", address.email.casefold()), 3, 900)
    user = db.query(User).filter_by(email=address.email).first()
    if user:
        mailbox = db.get(Mailbox, user.id) or Mailbox(user_id=user.id)
        code = secrets.token_urlsafe(32)
        mailbox.digest = sha256(code.encode()).hexdigest()
        mailbox.expires = int(time.time()) + 900
        db.add(mailbox)
        db.commit()
        tasks.add_task(deliver, user.email, code)
    return {"message": "If the address is registered, a code will arrive by email."}


@router.post("/account/password", status_code=204)
def change_password(change: PasswordChange, db: Session = Depends(get_db)):
    if not enabled():
        raise HTTPException(503, "Email recovery is not configured")
    if len(change.password.encode()) > 72:
        raise HTTPException(422, "Password exceeds 72 bytes")
    digest = sha256(change.code.encode()).hexdigest()
    pending = db.query(Mailbox).filter(Mailbox.digest == digest, Mailbox.expires > time.time())
    mailbox = pending.first()
    if not mailbox:
        raise HTTPException(400, "Invalid or expired code")
    user = db.get(User, mailbox.user_id)
    if pending.update({"digest": None, "expires": None, "verified_email": user.email},
                      synchronize_session=False) != 1:
        raise HTTPException(400, "Invalid or expired code")
    user.password = hash_password(change.password)
    db.commit()
