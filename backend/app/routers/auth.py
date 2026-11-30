from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..core.accounts import delete_user
from ..core.config import settings
from ..core.database import get_db
from ..core.deps import get_current_user, user_from_token
from ..core.email import email_layout, send_email
from ..core.ratelimit import RateLimit
from ..core.security import RESET_MINUTES, create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Login and Registration"])


def signed_in(user: models.User) -> dict:
    return {"token": create_token(user.id, user.token_version), "user": user}


def set_password(user: models.User, password: str) -> None:
    user.password_hash = hash_password(password)
    user.token_version += 1  # signs out other devices and cancels reset links


@router.post("/register", response_model=schemas.TokenOut, status_code=201,
             dependencies=[Depends(RateLimit(20, 600))])
def register(data: schemas.RegisterIn, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(models.User).where(models.User.email == email)):
        raise HTTPException(409, "An account with this e-mail already exists")
    user = models.User(
        name=data.name,
        email=email,
        phone=data.phone,
        district=data.district,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return signed_in(user)


@router.post("/login", response_model=schemas.TokenOut, dependencies=[Depends(RateLimit(15, 300))])
def login(data: schemas.LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(models.User).where(models.User.email == data.email.lower()))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Wrong e-mail or password")
    return signed_in(user)


@router.get("/me", response_model=schemas.UserOut)
def my_profile(user: models.User = Depends(get_current_user)):
    return user


@router.put("/me", response_model=schemas.UserOut)
def update_profile(
    data: schemas.ProfileUpdate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for key, value in data.model_dump().items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user


@router.post("/change-password", response_model=schemas.TokenOut,
             dependencies=[Depends(RateLimit(10, 600))])
def change_password(
    data: schemas.ChangePasswordIn,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns a new login token, because all earlier ones stop working."""
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Your current password is wrong")
    if data.new_password == data.current_password:
        raise HTTPException(400, "The new password must be different from the current one")
    set_password(user, data.new_password)
    db.commit()
    db.refresh(user)
    return signed_in(user)


def send_reset_email(email: str, name: str, token: str) -> None:
    # The token goes after "#", which browsers never send to a server, so it stays out of logs.
    link = f"{settings.app_url}/reset-password.html#token={token}"
    html = email_layout(
        "Reset your password",
        f"{name}, use the button below to choose a new password. The link works once, "
        f"for {RESET_MINUTES} minutes. If you did not ask for this, ignore this e-mail.",
        [],
        ("Choose a new password", link),
    )
    send_email(email, "Reset your password", html)


@router.post("/forgot-password", response_model=schemas.MessageOut,
             dependencies=[Depends(RateLimit(5, 900))])
def forgot_password(
    data: schemas.ForgotPasswordIn, background: BackgroundTasks, db: Session = Depends(get_db)
):
    if not settings.resend_api_key:
        raise HTTPException(503, "E-mail is not configured, so a reset link cannot be sent")
    user = db.scalar(select(models.User).where(models.User.email == data.email.lower()))
    if user:
        token = create_token(user.id, user.token_version, use="reset")
        background.add_task(send_reset_email, user.email, user.name, token)
    # The same answer either way, so nobody can find out who has an account.
    return {"message": "If an account uses this e-mail, a reset link has been sent to it."}


@router.post("/reset-password", response_model=schemas.MessageOut,
             dependencies=[Depends(RateLimit(10, 600))])
def reset_password(data: schemas.ResetPasswordIn, db: Session = Depends(get_db)):
    user = user_from_token(db, data.token, use="reset")
    if user is None:
        raise HTTPException(400, "This reset link is invalid or has expired. Ask for a new one.")
    set_password(user, data.new_password)
    db.commit()
    return {"message": "Your password has been changed. You can log in now."}


@router.post("/delete-account", status_code=204, dependencies=[Depends(RateLimit(10, 600))])
def delete_account(
    data: schemas.DeleteAccountIn,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.password, user.password_hash):
        raise HTTPException(400, "Your password is wrong")
    if user.role == "admin":
        admins = db.scalar(select(func.count(models.User.id)).where(models.User.role == "admin"))
        if admins <= 1:
            raise HTTPException(400, "You are the only admin. Make another member an admin first.")
    delete_user(db, user)
