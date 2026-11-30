"""Choosing volunteers and sending SOS e-mails."""
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.database import SessionLocal
from ...core.email import email_layout, send_email
from ...models import User
from .models import SosAlert, SosNotification

MAX_VOLUNTEERS_EMAILED = 20  # protects the free e-mail quota


def alert_link(alert_id: int) -> str:
    return f"{settings.app_url}/features/sos/?alert={alert_id}"


def queue_notifications(db: Session, alert: SosAlert) -> int:
    """Records a pending e-mail for designated volunteers, those in the same district first."""
    done = {n.volunteer_id for n in alert.notifications}
    same_district_first = case((User.district == alert.district, 0), else_=1)
    volunteers = db.scalars(
        select(User)
        .where(User.is_volunteer, User.id != alert.user_id)
        .order_by(same_district_first, User.id)
    )
    new = [v for v in volunteers if v.id not in done][:MAX_VOLUNTEERS_EMAILED]
    for volunteer in new:
        alert.notifications.append(SosNotification(volunteer_id=volunteer.id))
    return len(new)


def send_notifications(alert_id: int) -> None:
    """Runs after the response is returned, so the SOS is saved without waiting for e-mails."""
    with SessionLocal() as db:
        alert = db.get(SosAlert, alert_id)
        if alert is None:
            return
        for note in alert.notifications:
            if note.status != "queued":
                continue
            html = email_layout(
                f"SOS: {alert.emergency_type} emergency in {alert.district}",
                f"{note.volunteer.name}, someone needs help. Open the alert to respond.",
                [
                    ("Name", alert.user.name),
                    ("Phone", alert.phone),
                    ("Message", alert.message),
                    ("Place", alert.location_note),
                    ("District", alert.district),
                    ("Map", f"https://www.google.com/maps/search/?api=1&query={alert.latitude},{alert.longitude}"),
                ],
                ("Open the SOS alert", alert_link(alert.id)),
            )
            result = send_email(note.volunteer.email, f"SOS: {alert.emergency_type} in {alert.district}", html)
            note.status, note.detail = result.status, result.detail
            db.commit()


def notify_requester(alert_id: int, volunteer_name: str, volunteer_phone: str) -> None:
    """Tells the person in need that a volunteer is coming."""
    with SessionLocal() as db:
        alert = db.get(SosAlert, alert_id)
        if alert is None:
            return
        html = email_layout(
            "A volunteer is on the way",
            f"{alert.user.name}, your SOS has been answered.",
            [("Volunteer", volunteer_name), ("Phone", volunteer_phone)],
            ("Open your SOS alert", alert_link(alert.id)),
        )
        send_email(alert.user.email, "A volunteer is responding to your SOS", html)
