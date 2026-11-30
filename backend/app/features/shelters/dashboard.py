"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import AssistanceRequest, DisasterAlert, Shelter


def stats(db: Session, user) -> list[dict]:
    shelters = db.scalar(select(func.count(Shelter.id)).where(Shelter.status == "open"))
    query = select(func.count(AssistanceRequest.id)).where(AssistanceRequest.status.in_(["pending", "assigned"]))
    responder = user.role == "admin" or user.is_volunteer
    if not responder:
        query = query.where(AssistanceRequest.user_id == user.id)
    return [
        {"label": "Open shelters", "value": shelters},
        {"label": "Active assistance requests" if responder else "My active requests", "value": db.scalar(query)},
    ]


def activity(db: Session, user) -> list[dict]:
    alerts = db.scalars(select(DisasterAlert).order_by(DisasterAlert.id.desc()).limit(5))
    items = [
        {
            "text": f"{a.severity.title()} alert: {a.title} ({a.district or 'whole country'})",
            "time": a.created_at,
            "link": "/features/shelters/#weather",
        }
        for a in alerts
    ]
    query = select(AssistanceRequest).order_by(AssistanceRequest.id.desc()).limit(5)
    responder = user.role == "admin" or user.is_volunteer
    if not responder:
        query = query.where(AssistanceRequest.user_id == user.id)
    items += [
        {
            "text": f"Assistance request: {r.assistance_type} for {r.people_count} ({r.status})",
            "time": r.created_at,
            "link": "/features/shelters/manage.html" if responder else "/features/shelters/#mine",
        }
        for r in db.scalars(query)
    ]
    return items
