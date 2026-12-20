from fastapi import APIRouter,Depends,HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.database import get_db
from app.schemas.User import UserCreate,UserResponse,UserLogin
from app.models.user import User
from app.utils.security import hash_password,verify_password
from app.utils.jwt import create_access_token, password_version
from routers.recovery import enabled, Mailbox, Address
from app.dependencies.auth import get_current_user

from app.dependencies.limits import check_limit

router=APIRouter()
DUMMY_HASH = hash_password("timing-only-placeholder")

@router.post("/register")
def register_user(
    user: UserCreate,
    db: Session = Depends(get_db)
):
    if enabled():
        try:
            Address(email=user.email)
        except ValueError:
            raise HTTPException(422, "Enter a valid email address")
    if len(user.password.encode()) > 72:
        raise HTTPException(422, "Password exceeds 72 bytes")
    existing_user = db.query(User).filter(
        (User.username == user.username) | (User.email == user.email)
    ).first()
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Username or Email is already registered."
        )

    new_user = User(
        username=user.username,
        password=hash_password(user.password),
        email=user.email
    )

    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "Username or Email is already registered.")
    db.refresh(new_user)

    return {
        "message": "User Created Succesfully",
        "verification_required": enabled(),
        "user_id": new_user.id
    }

# @router.get("/users",response_model=list[UserResponse])
# def get_users(
#     db:Session=Depends(get_db)
# ):
#     users=db.query(User).all()

#     return users

@router.get("/users/{user_id}", response_model=UserResponse)
def get_user_by_id(
    user_id: int,
    current_user: User = Depends(get_current_user),  # require authentication
    db: Session = Depends(get_db)
):
    # Users can only fetch their own profile
    if current_user.id != user_id:
        raise HTTPException(status_code=403, detail="You are not allowed to access this user's profile.")
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return user


@router.post("/login")
def login(user_data:OAuth2PasswordRequestForm = Depends(),db:Session=Depends(get_db)):
    check_limit(("login-account", user_data.username[:254].casefold()), 5)
    user = db.query(User).filter(User.email == user_data.username).first()
    password = user_data.password
    valid = len(password.encode()) <= 72 and verify_password(password, user.password if user else DUMMY_HASH)
    if not valid or not user:
        raise HTTPException(401, "Invalid credentials")

    if enabled():
        mailbox = db.get(Mailbox, user.id)
        if not mailbox or mailbox.verified_email != user.email:
            raise HTTPException(403, "Verify your email and set your password first.")
    access_token=create_access_token(
        {
            "sub":str(user.id), "version": password_version(user.password)
        }
    )
    return {
        "access_token":access_token,
        "token_type":"bearer"
    }

@router.get("/token-info")
def token_info(current_user: User = Depends(get_current_user)):
    """Return basic info about the currently authenticated user.

    Token is read from the Authorization: Bearer <token> header — never from URL params.
    """
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
    }

@router.get("/me")
def get_me(
    current_user:User=Depends(get_current_user)
):
    return {
        "id":current_user.id,
        "username":current_user.username,
        "email":current_user.email
    }