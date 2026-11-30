"""One closed sample alert, so the history is not empty in demonstrations."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from .models import SosAlert


def seed(db: Session) -> None:
    if db.scalar(select(SosAlert.id).limit(1)):
        return
    user = db.scalar(select(User).where(User.email == "nusrat@example.com"))
    if user:
        db.add(SosAlert(
            user_id=user.id, emergency_type="flood", message="Sample alert: water entered the ground floor.",
            phone=user.phone, latitude=23.8750, longitude=90.3980, location_note="Sector 7",
            district=user.district, status="resolved", closed_at=datetime.now(timezone.utc),
        ))
