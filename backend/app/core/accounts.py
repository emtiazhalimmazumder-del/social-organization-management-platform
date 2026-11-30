"""Removing a member account."""
from sqlalchemy.orm import Session

from ..models import User
from .features import load_features


def delete_user(db: Session, user: User) -> None:
    """Deletes a member. Each feature may first tidy up, or refuse by raising an HTTPException.

    A feature does this by defining before_user_delete(db, user).
    """
    for feature in load_features():
        hook = getattr(feature, "before_user_delete", None)
        if hook:
            hook(db, user)
    db.delete(user)
    db.commit()
