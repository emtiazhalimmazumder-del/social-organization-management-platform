"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Campaign, Donation
from .service import receipt_no


def stats(db: Session, user) -> list[dict]:
    active = db.scalar(select(func.count(Campaign.id)).where(Campaign.status == "active"))
    raised = db.scalar(select(func.coalesce(func.sum(Donation.amount), 0)).where(Donation.status == "confirmed"))
    result = [{"label": "Active campaigns", "value": active}, {"label": "Funds raised (Tk)", "value": f"{raised:,}"}]
    if user.role == "admin":
        waiting = db.scalar(select(func.count(Donation.id)).where(Donation.status == "pending"))
        result.append({"label": "Donations to confirm", "value": waiting})
    return result


def activity(db: Session, user) -> list[dict]:
    items = [
        {"text": f"New campaign: {c.title}", "time": c.created_at, "link": f"/features/campaigns/?campaign={c.id}"}
        for c in db.scalars(select(Campaign).order_by(Campaign.id.desc()).limit(3))
    ]
    mine = db.scalars(select(Donation).where(Donation.donor_id == user.id).order_by(Donation.id.desc()).limit(3))
    for d in mine:
        number = f" ({receipt_no(d)})" if d.status == "confirmed" else ""
        items.append({
            "text": f"Your donation of Tk {d.amount:,} to {d.campaign.title} is {d.status}{number}",
            "time": d.decided_at or d.created_at,
            "link": "/features/campaigns/#mine",
        })
    return items
