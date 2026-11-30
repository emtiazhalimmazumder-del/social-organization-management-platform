"""Sample donors and one request, for demonstrations."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from .models import BloodRequest, Donor

SAMPLES = [
    # e-mail, blood group, area
    ("rahim@example.com", "O+", "Mirpur"),
    ("karima@example.com", "A+", "Dhanmondi"),
    ("sajid@example.com", "B+", "Agrabad"),
    ("nusrat@example.com", "AB-", "Uttara"),
    ("tanvir@example.com", "O-", "Zindabazar"),
]


def seed(db: Session) -> None:
    for email, group, area in SAMPLES:
        user = db.scalar(select(User).where(User.email == email))
        if user and not db.scalar(select(Donor).where(Donor.user_id == user.id)):
            db.add(Donor(user_id=user.id, blood_group=group, district=user.district, area=area, phone=user.phone))
    if not db.scalar(select(BloodRequest.id).limit(1)):
        db.add(BloodRequest(
            requester_name="Farhana Islam", contact_phone="01800000000", blood_group="A+", district="Dhaka",
            hospital="Dhaka Medical College Hospital", units=2, urgency="urgent",
            needed_by=date.today() + timedelta(days=3), note="Surgery patient", manage_code_hash="0" * 64,
        ))
