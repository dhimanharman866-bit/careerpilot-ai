from app.dependencies.limits import check_limit
from fastapi import Request, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.utils.jwt import verify_access_token, password_version

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    # verify_access_token raises HTTPException 401 on invalid/expired token
    payload = verify_access_token(token)

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Token payload is malformed.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User associated with this token no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("version") != password_version(user.password):
        raise HTTPException(401, "Session expired")
    from routers.recovery import enabled, Mailbox
    if enabled():
        mailbox = db.get(Mailbox, user.id)
        if not mailbox or mailbox.verified_email != user.email:
            raise HTTPException(401, "Email verification required")
    if request.method == "POST" or request.url.path.startswith(("/interview/report/", "/placement")):
        check_limit(("user", user.id), 20)
        check_limit(("hour", user.id), 100, 3600)
    return user
