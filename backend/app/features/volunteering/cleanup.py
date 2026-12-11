"""Tidying up when a member account is deleted."""
from sqlalchemy import update
from sqlalchemy.orm import Session

from .models import ChatMessage


def before_user_delete(db: Session, user) -> None:
    """Hours, registrations, the profile and room memberships go with the account. Chat messages stay for the other
    members' sake, but they no longer show the member's name."""
    db.execute(update(ChatMessage).where(ChatMessage.user_id == user.id).values(user_name="Deleted member"))
