"""Blood group matching and donor notification."""
from datetime import date, timedelta

from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.database import SessionLocal
from ...core.email import email_layout, send_email
from .models import BloodNotification, BloodRequest, Donor

# Which donor groups can give red blood cells to a patient of a given group.
CAN_RECEIVE_FROM = {
    "A+": ["A+", "A-", "O+", "O-"],
    "A-": ["A-", "O-"],
    "B+": ["B+", "B-", "O+", "O-"],
    "B-": ["B-", "O-"],
    "AB+": ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"],
    "AB-": ["A-", "B-", "AB-", "O-"],
    "O+": ["O+", "O-"],
    "O-": ["O-"],
}
DONATION_GAP_DAYS = 90  # a donor should wait this long between two donations
MAX_EMAILS_PER_REQUEST = 20  # protects the free e-mail quota


def next_eligible_date(donor: Donor) -> date | None:
    """The date a donor may donate again, or None if they may donate today."""
    if donor.last_donation_date is None:
        return None
    next_date = donor.last_donation_date + timedelta(days=DONATION_GAP_DAYS)
    return next_date if next_date > date.today() else None


def eligible_filter():
    cutoff = date.today() - timedelta(days=DONATION_GAP_DAYS)
    return or_(Donor.last_donation_date.is_(None), Donor.last_donation_date <= cutoff)


def find_matches(db: Session, request: BloodRequest) -> list[Donor]:
    """Suitable donors: compatible group, same district, available and eligible. Exact group first."""
    query = select(Donor).where(
        Donor.blood_group.in_(CAN_RECEIVE_FROM[request.blood_group]),
        Donor.district == request.district,
        Donor.available,
        eligible_filter(),
    )
    if request.requester_id:
        query = query.where(Donor.user_id != request.requester_id)
    exact_first = case((Donor.blood_group == request.blood_group, 0), else_=1)
    return list(db.scalars(query.order_by(exact_first, Donor.id)))


def queue_notifications(db: Session, request: BloodRequest) -> int:
    """Records a pending notification for every suitable donor not yet notified. Returns how many."""
    done = {n.donor_id for n in request.notifications}
    new = [d for d in find_matches(db, request) if d.id not in done][:MAX_EMAILS_PER_REQUEST]
    for donor in new:
        request.notifications.append(BloodNotification(donor_id=donor.id))
    return len(new)


def send_notifications(request_id: int) -> None:
    """Runs after the response is returned, so the person posting does not wait for e-mails."""
    with SessionLocal() as db:
        request = db.get(BloodRequest, request_id)
        if request is None:
            return
        for note in request.notifications:
            if note.status != "queued":
                continue
            html = email_layout(
                f"{request.blood_group} blood needed in {request.district}",
                f"Hello {note.donor.user.name}, you are a suitable donor for this request.",
                [
                    ("Blood group", request.blood_group),
                    ("Units", str(request.units)),
                    ("Urgency", request.urgency.title()),
                    ("Hospital", f"{request.hospital}, {request.district}"),
                    ("Needed by", request.needed_by.strftime("%d %b %Y")),
                    ("Contact", f"{request.requester_name}, {request.contact_phone}"),
                    ("Note", request.note),
                ],
                ("View the request", f"{settings.app_url}/features/blood/?request={request.id}#requests"),
            )
            subject = f"{request.urgency.title()}: {request.blood_group} blood needed in {request.district}"
            result = send_email(note.donor.user.email, subject, html)
            note.status, note.detail = result.status, result.detail
            db.commit()
