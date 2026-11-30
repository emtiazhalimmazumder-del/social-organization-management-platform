"""Tidying up when a member account is deleted."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ACTIVE, SosAlert, SosResponder


def before_user_delete(db: Session, user) -> None:
    """Refuses while the member needs help; reopens alerts that lose their only volunteer."""
    own = db.scalar(select(SosAlert.id).where(SosAlert.user_id == user.id, SosAlert.status.in_(ACTIVE)))
    if own:
        raise HTTPException(400, "This account has an active SOS alert. Resolve or cancel it first.")
    helping = db.scalars(
        select(SosAlert).join(SosAlert.responders)
        .where(SosResponder.volunteer_id == user.id, SosAlert.status.in_(ACTIVE))
    ).all()
    for alert in helping:
        if all(r.volunteer_id == user.id for r in alert.responders):
            alert.status = "open"
