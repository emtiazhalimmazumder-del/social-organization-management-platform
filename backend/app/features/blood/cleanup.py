"""Tidying up when a member account is deleted."""
from sqlalchemy import update
from sqlalchemy.orm import Session

from .models import BloodRequest


def before_user_delete(db: Session, user) -> None:
    """Closes the member's open blood requests, which nobody could manage afterwards."""
    db.execute(
        update(BloodRequest)
        .where(BloodRequest.requester_id == user.id, BloodRequest.status == "open")
        .values(status="cancelled")
    )
