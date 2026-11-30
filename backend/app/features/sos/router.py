from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ...core.config import settings
from ...core.database import get_db
from ...core.deps import get_current_user
from ...core.ratelimit import RateLimit
from ...models import User
from ..shelters.service import nearest_shelters
from . import schemas, service
from .models import ACTIVE, SosAlert, SosResponder, SosUpdate

router = APIRouter(prefix="/sos", tags=["Emergency SOS"])


def sos_out(alert: SosAlert, user: User) -> dict:
    fields = ("id", "phone", "emergency_type", "message", "latitude", "longitude", "location_note",
              "district", "status", "created_at", "closed_at")
    return {
        **{f: getattr(alert, f) for f in fields},
        "name": alert.user.name,
        "responder_count": len(alert.responders),
        "notified_count": len(alert.notifications),
        "mine": alert.user_id == user.id,
    }


def find_alert(db: Session, alert_id: int, user: User) -> SosAlert:
    """An alert is visible to its owner, to volunteers and to admins only."""
    alert = db.get(SosAlert, alert_id)
    if alert is None or not (alert.user_id == user.id or user.is_volunteer or user.role == "admin"):
        raise HTTPException(404, "SOS alert not found")
    return alert


def require_active(alert: SosAlert) -> None:
    if alert.status not in ACTIVE:
        raise HTTPException(400, "This SOS alert is closed")


def my_response(alert: SosAlert, user: User) -> SosResponder | None:
    return next((r for r in alert.responders if r.volunteer_id == user.id), None)


def detail_out(db: Session, alert: SosAlert, user: User) -> dict:
    response = my_response(alert, user)
    owner = alert.user_id == user.id
    admin = user.role == "admin"
    active = alert.status in ACTIVE
    return {
        **sos_out(alert, user),
        "responders": [
            {"name": r.volunteer.name, "phone": r.volunteer.phone, "status": r.status, "created_at": r.created_at}
            for r in alert.responders
        ],
        "updates": [
            {"author": u.author.name, "message": u.message, "created_at": u.created_at} for u in alert.updates
        ],
        "notifications": [
            {"volunteer_name": n.volunteer.name, "status": n.status, "detail": n.detail}
            for n in alert.notifications
        ],
        "nearby_shelters": nearest_shelters(db, alert.latitude, alert.longitude, limit=3),
        "my_response": response.status if response else None,
        "can_respond": active and user.is_volunteer and not owner and response is None,
        "can_post_update": active and (owner or admin or response is not None),
        "can_resolve": active and (owner or admin or response is not None),
        "can_cancel": active and (owner or admin),
    }


@router.post("", response_model=schemas.SosCreated, status_code=201, dependencies=[Depends(RateLimit(10, 600))])
def send_sos(
    data: schemas.SosIn,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Saves the alert and e-mails the designated volunteers."""
    # Lock the member's row so a double click cannot create two active alerts.
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    existing = db.scalar(select(SosAlert.id).where(SosAlert.user_id == user.id, SosAlert.status.in_(ACTIVE)))
    if existing:
        raise HTTPException(409, "You already have an active SOS alert. Open it under My alerts.")
    alert = SosAlert(**data.model_dump(), user_id=user.id)
    db.add(alert)
    db.flush()
    service.queue_notifications(db, alert)
    db.commit()
    db.refresh(alert)
    background.add_task(service.send_notifications, alert.id)
    return {**sos_out(alert, user), "email_configured": bool(settings.resend_api_key)}


@router.get("", response_model=list[schemas.SosOut])
def list_sos(
    status: str = "active",
    emergency_type: str = "",
    district: str = "",
    mine: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Volunteers and admins see every alert; other members see their own."""
    query = select(SosAlert).options(selectinload(SosAlert.responders), selectinload(SosAlert.notifications))
    if mine or not (user.is_volunteer or user.role == "admin"):
        query = query.where(SosAlert.user_id == user.id)
    if status == "active":
        query = query.where(SosAlert.status.in_(ACTIVE))
    elif status != "all":
        query = query.where(SosAlert.status == status)
    if emergency_type:
        query = query.where(SosAlert.emergency_type == emergency_type)
    if district:
        query = query.where(SosAlert.district == district)
    return [sos_out(a, user) for a in db.scalars(query.order_by(SosAlert.id.desc()).limit(100))]


@router.get("/{alert_id}", response_model=schemas.SosDetail)
def get_sos(alert_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return detail_out(db, find_alert(db, alert_id, user), user)


@router.post("/{alert_id}/respond", response_model=schemas.SosDetail, status_code=201)
def respond(
    alert_id: int,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """A volunteer accepts the alert and is marked as on the way."""
    alert = find_alert(db, alert_id, user)
    require_active(alert)
    if not user.is_volunteer:
        raise HTTPException(403, "Only designated volunteers can respond")
    if alert.user_id == user.id:
        raise HTTPException(400, "You cannot respond to your own SOS")
    if my_response(alert, user):
        raise HTTPException(409, "You are already responding")
    alert.responders.append(SosResponder(volunteer_id=user.id))
    alert.updates.append(SosUpdate(author_id=user.id, message="I am on the way."))
    alert.status = "responding"
    db.commit()
    background.add_task(service.notify_requester, alert.id, user.name, user.phone)
    return detail_out(db, alert, user)


@router.patch("/{alert_id}/respond", response_model=schemas.SosDetail)
def mark_arrived(
    alert_id: int, data: schemas.ArrivedIn,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    alert = find_alert(db, alert_id, user)
    require_active(alert)
    response = my_response(alert, user)
    if not response:
        raise HTTPException(400, "You are not responding to this alert")
    if response.status != data.status:
        response.status = data.status
        alert.updates.append(SosUpdate(author_id=user.id, message="I have arrived."))
        db.commit()
    return detail_out(db, alert, user)


@router.delete("/{alert_id}/respond", response_model=schemas.SosDetail)
def withdraw(alert_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alert = find_alert(db, alert_id, user)
    require_active(alert)
    response = my_response(alert, user)
    if not response:
        raise HTTPException(400, "You are not responding to this alert")
    alert.responders.remove(response)
    alert.updates.append(SosUpdate(author_id=user.id, message="I can no longer respond."))
    if not alert.responders:
        alert.status = "open"
    db.commit()
    return detail_out(db, alert, user)


@router.post("/{alert_id}/updates", response_model=schemas.SosDetail, status_code=201)
def post_update(
    alert_id: int, data: schemas.UpdateIn,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    alert = find_alert(db, alert_id, user)
    require_active(alert)
    if not (alert.user_id == user.id or user.role == "admin" or my_response(alert, user)):
        raise HTTPException(403, "Respond to the alert before posting updates")
    alert.updates.append(SosUpdate(author_id=user.id, message=data.message))
    db.commit()
    return detail_out(db, alert, user)


@router.patch("/{alert_id}/status", response_model=schemas.SosDetail)
def close_sos(
    alert_id: int, data: schemas.StatusIn,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    alert = find_alert(db, alert_id, user)
    require_active(alert)
    owner_or_admin = alert.user_id == user.id or user.role == "admin"
    allowed = owner_or_admin or (data.status == "resolved" and my_response(alert, user))
    if not allowed:
        raise HTTPException(403, "You cannot close this SOS alert")
    alert.status = data.status
    alert.closed_at = datetime.now(timezone.utc)
    alert.updates.append(SosUpdate(author_id=user.id, message=f"Alert marked as {data.status}."))
    db.commit()
    return detail_out(db, alert, user)


@router.post("/{alert_id}/notify", dependencies=[Depends(RateLimit(5, 600))])
def notify_again(
    alert_id: int,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retries failed e-mails and notifies volunteers added after the alert was sent."""
    alert = find_alert(db, alert_id, user)
    require_active(alert)
    if not (alert.user_id == user.id or user.role == "admin"):
        raise HTTPException(403, "Only the sender can do this")
    retry = [n for n in alert.notifications if n.status in ("failed", "skipped")]
    for note in retry:
        note.status, note.detail = "queued", ""
    added = service.queue_notifications(db, alert)
    db.commit()
    background.add_task(service.send_notifications, alert.id)
    return {"new_volunteers": added, "retried": len(retry)}
