"""What this feature shows on the dashboard. Members only see their own alerts."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import ACTIVE, SosAlert


def _visible(query, user):
    if user.role == "admin" or user.is_volunteer:
        return query
    return query.where(SosAlert.user_id == user.id)


def stats(db: Session, user) -> list[dict]:
    query = _visible(select(func.count(SosAlert.id)).where(SosAlert.status.in_(ACTIVE)), user)
    name = "Active SOS alerts" if user.role == "admin" or user.is_volunteer else "My active SOS alerts"
    return [{"label": name, "value": db.scalar(query)}]


def activity(db: Session, user) -> list[dict]:
    alerts = db.scalars(_visible(select(SosAlert).order_by(SosAlert.id.desc()).limit(5), user))
    return [
        {
            "text": f"SOS: {a.emergency_type} in {a.district} ({a.status})",
            "time": a.created_at,
            "link": f"/features/sos/?alert={a.id}",
        }
        for a in alerts
    ]
