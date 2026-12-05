"""Tidying up when a member account is deleted."""
from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

from .models import DonationOffer, NeedRequest


def before_user_delete(db: Session, user) -> None:
    """Cancels what is still waiting. Received donations and handed-out items stay in the records."""
    db.execute(update(DonationOffer).where(DonationOffer.donor_id == user.id, DonationOffer.status == "pledged")
               .values(status="cancelled"))
    db.execute(update(NeedRequest).where(NeedRequest.user_id == user.id, NeedRequest.status == "pending")
               .values(status="cancelled", closed_at=datetime.now(timezone.utc)))
