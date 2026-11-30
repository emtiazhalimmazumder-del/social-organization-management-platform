"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import BloodRequest, Donor


def stats(db: Session, user) -> list[dict]:
    donors = db.scalar(select(func.count(Donor.id)).where(Donor.available))
    open_requests = db.scalar(select(func.count(BloodRequest.id)).where(BloodRequest.status == "open"))
    return [
        {"label": "Available blood donors", "value": donors},
        {"label": "Open blood requests", "value": open_requests},
    ]


def activity(db: Session, user) -> list[dict]:
    requests = db.scalars(select(BloodRequest).order_by(BloodRequest.id.desc()).limit(5))
    return [
        {
            "text": f"Blood request: {r.units} unit(s) of {r.blood_group} in {r.district} ({r.status})",
            "time": r.created_at,
            "link": f"/features/blood/?request={r.id}#requests",
        }
        for r in requests
    ]
