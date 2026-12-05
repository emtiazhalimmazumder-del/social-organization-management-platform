"""Sample campaigns and donations, for demonstrations. Replace them with real data."""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from .models import Campaign, Donation

CAMPAIGNS = [
    # title, description, category, goal, days until deadline, payment info
    ("School books for 200 children (sample)",
     "Buy books, bags and stationery for children in rural primary schools before the new school year.",
     "education", 100000, 60, "bKash (send money): 01700000000. Bank: Sample Bank, A/C 1234567890."),
    ("Free medical camp in Sylhet (sample)",
     "Doctors, medicine and basic tests for families who cannot afford treatment.",
     "health", 250000, 30, "bKash (send money): 01700000000. Nagad: 01800000000."),
    ("Flood relief food packs (sample)",
     "Rice, lentils, oil and clean water for families whose homes were flooded.",
     "relief", 150000, 20, "bKash (send money): 01700000000."),
]
# campaign index, donor e-mail, amount, method, transaction id, status
DONATIONS = [
    (0, "rahim@example.com", 5000, "bkash", "DEMO-1001", "confirmed"),
    (0, "karima@example.com", 12000, "bank", "DEMO-1002", "confirmed"),
    (1, "nusrat@example.com", 3000, "nagad", "DEMO-1003", "confirmed"),
    (1, "sajid@example.com", 20000, "bkash", "DEMO-1004", "confirmed"),
    (2, "tanvir@example.com", 1500, "bkash", "DEMO-1005", "confirmed"),
    (2, "rahim@example.com", 800, "bkash", "DEMO-1006", "pending"),
]


def seed(db: Session) -> None:
    if db.scalar(select(Campaign.id).limit(1)):
        return
    admin = db.scalar(select(User).where(User.role == "admin"))
    campaigns = []
    for title, text, category, goal, days, payment in CAMPAIGNS:
        campaign = Campaign(title=title, description=text, category=category, goal_amount=goal,
                            deadline=date.today() + timedelta(days=days), payment_info=payment,
                            created_by=admin.id if admin else None)
        db.add(campaign)
        campaigns.append(campaign)
    db.flush()
    now = datetime.now(timezone.utc)
    for index, email, amount, method, ref, status in DONATIONS:
        donor = db.scalar(select(User).where(User.email == email))
        if donor:
            db.add(Donation(campaign_id=campaigns[index].id, donor_id=donor.id, donor_name=donor.name, amount=amount,
                            method=method, transaction_ref=ref, status=status,
                            decided_at=now if status == "confirmed" else None,
                            decided_by=admin.id if admin and status == "confirmed" else None))
