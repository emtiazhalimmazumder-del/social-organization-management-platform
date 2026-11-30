"""Reusable dependencies that identify the logged-in user."""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..models import User
from .database import get_db
from .security import read_token

bearer = HTTPBearer(auto_error=False)


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User | None:
    if credentials is None:
        return None
    return user_from_token(db, credentials.credentials)


def user_from_token(db: Session, token: str, use: str = "login") -> User | None:
    claims = read_token(token, use)
    if claims is None:
        return None
    user = db.get(User, claims[0])
    # A token made before the last password change is no longer accepted.
    return user if user and user.token_version == claims[1] else None


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise HTTPException(401, "Please log in to continue")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Only an admin can do this")
    return user
