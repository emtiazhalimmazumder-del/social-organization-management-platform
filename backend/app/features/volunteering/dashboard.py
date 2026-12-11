"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import VolEvent, VolRegistration
from .service import hour_summary, utcnow


def stats(db: Session, user) -> list[dict]:
    summary = hour_summary(db, user)
    upcoming = db.scalar(select(func.count(VolEvent.id)).where(VolEvent.status == "scheduled", VolEvent.starts_at >= utcnow()))
    return [{"label": "Volunteer activities coming up", "value": upcoming},
            {"label": "My volunteer hours", "value": summary["approved_hours"]}]


def activity(db: Session, user) -> list[dict]:
    mine = db.execute(select(VolEvent).join(VolRegistration, VolRegistration.event_id == VolEvent.id)
                      .where(VolRegistration.user_id == user.id, VolEvent.status == "scheduled", VolEvent.starts_at >= utcnow())
                      .order_by(VolEvent.starts_at).limit(3)).scalars()
    return [{"text": f"You are registered: {e.title}", "time": e.starts_at, "link": "/features/volunteering/#activities"} for e in mine]
