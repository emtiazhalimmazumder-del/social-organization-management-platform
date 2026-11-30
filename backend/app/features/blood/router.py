import hashlib
import hmac
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session, selectinload

from ...core.config import settings
from ...core.database import get_db
from ...core.deps import get_current_user, get_optional_user
from ...core.ratelimit import RateLimit
from ...models import User
from . import schemas, service
from .models import BloodRequest, BloodResponse, Donor

router = APIRouter()


def hash_code(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def donor_out(donor: Donor, show_phone: bool, own: bool = False) -> dict:
    next_date = service.next_eligible_date(donor)
    return {
        "id": donor.id,
        "name": donor.user.name,
        "blood_group": donor.blood_group,
        "district": donor.district,
        "area": donor.area,
        "phone": donor.phone if show_phone else None,
        "available": donor.available,
        "eligible": next_date is None,
        "next_eligible_date": next_date,
        "last_donation_date": donor.last_donation_date if own else None,
    }


def request_out(request: BloodRequest, show_phone: bool) -> dict:
    fields = ("id", "requester_name", "blood_group", "district", "hospital", "units", "urgency",
              "needed_by", "note", "status", "created_at")
    return {
        **{f: getattr(request, f) for f in fields},
        "contact_phone": request.contact_phone if show_phone else None,
        "notified": len(request.notifications),
        "responders": len(request.responses),
    }


def my_donor(db: Session, user: User) -> Donor | None:
    return db.scalar(select(Donor).where(Donor.user_id == user.id))


def find_request(db: Session, request_id: int) -> BloodRequest:
    request = db.get(BloodRequest, request_id)
    if request is None:
        raise HTTPException(404, "Blood request not found")
    return request


def can_manage(request: BloodRequest, user: User | None, code: str | None) -> bool:
    """The poster (by account or code) and admins may manage a request."""
    if user and (user.role == "admin" or user.id == request.requester_id):
        return True
    return bool(code) and hmac.compare_digest(hash_code(code), request.manage_code_hash)


# ---------- Donors ----------
@router.get("/donors", response_model=list[schemas.DonorOut], tags=["Blood Donors"])
def search_donors(
    blood_group: schemas.BloodGroup | None = None,
    district: str = "",
    search: str = "",
    compatible: bool = True,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Available donors. With compatible=true, every group that can donate to `blood_group` is included."""
    query = select(Donor).join(Donor.user).options(selectinload(Donor.user)).where(Donor.available)
    if blood_group:
        groups = service.CAN_RECEIVE_FROM[blood_group] if compatible else [blood_group]
        query = query.where(Donor.blood_group.in_(groups))
        query = query.order_by(case((Donor.blood_group == blood_group, 0), else_=1))
    if district:
        query = query.where(Donor.district == district)
    if search:
        query = query.where(
            or_(Donor.area.icontains(search, autoescape=True), User.name.icontains(search, autoescape=True))
        )
    donors = db.scalars(query.order_by(User.name).limit(100)).all()
    result = [donor_out(d, show_phone=user is not None) for d in donors]
    return sorted(result, key=lambda d: not d["eligible"])  # donors who can donate today first


@router.get("/donors/me", response_model=schemas.DonorOut | None, tags=["Blood Donors"])
def get_my_donor_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    donor = my_donor(db, user)
    return donor_out(donor, show_phone=True, own=True) if donor else None


@router.put("/donors/me", response_model=schemas.DonorOut, tags=["Blood Donors"])
def save_my_donor_profile(
    data: schemas.DonorIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Registers the logged-in member as a donor, or updates their donor profile."""
    donor = my_donor(db, user) or Donor(user_id=user.id)
    for key, value in data.model_dump().items():
        setattr(donor, key, value)
    db.add(donor)
    db.commit()
    db.refresh(donor)
    return donor_out(donor, show_phone=True, own=True)


@router.delete("/donors/me", status_code=204, tags=["Blood Donors"])
def delete_my_donor_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    donor = my_donor(db, user)
    if not donor:
        raise HTTPException(404, "You are not registered as a donor")
    db.delete(donor)
    db.commit()


# ---------- Blood requests ----------
@router.post("/blood-requests", response_model=schemas.RequestCreated, status_code=201,
             tags=["Blood Requests"], dependencies=[Depends(RateLimit(5, 600))])
def post_blood_request(
    data: schemas.RequestIn,
    background: BackgroundTasks,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Anyone may post. Suitable donors are e-mailed in the background."""
    code = secrets.token_urlsafe(6)
    request = BloodRequest(
        **data.model_dump(), requester_id=user.id if user else None, manage_code_hash=hash_code(code)
    )
    db.add(request)
    db.flush()
    service.queue_notifications(db, request)
    db.commit()
    db.refresh(request)
    background.add_task(service.send_notifications, request.id)
    return {**request_out(request, True), "manage_code": code,
            "email_configured": bool(settings.resend_api_key)}


@router.get("/blood-requests", response_model=list[schemas.RequestOut], tags=["Blood Requests"])
def list_blood_requests(
    status: str = "open",
    blood_group: str = "",
    district: str = "",
    urgency: str = "",
    mine: bool = False,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = select(BloodRequest).options(
        selectinload(BloodRequest.notifications), selectinload(BloodRequest.responses)
    )
    if status != "all":
        query = query.where(BloodRequest.status == status)
    if blood_group:
        query = query.where(BloodRequest.blood_group == blood_group)
    if district:
        query = query.where(BloodRequest.district == district)
    if urgency:
        query = query.where(BloodRequest.urgency == urgency)
    if mine:
        if user is None:
            raise HTTPException(401, "Please log in to see your requests")
        query = query.where(BloodRequest.requester_id == user.id)
    requests = db.scalars(query.order_by(BloodRequest.id.desc()).limit(100)).all()
    return [request_out(r, show_phone=user is not None) for r in requests]


@router.get("/blood-requests/{request_id}", response_model=schemas.RequestDetail, tags=["Blood Requests"])
def get_blood_request(
    request_id: int,
    x_manage_code: str | None = Header(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    request = find_request(db, request_id)
    manager = can_manage(request, user, x_manage_code)
    donor = my_donor(db, user) if user else None
    responded = bool(donor) and any(r.donor_id == donor.id for r in request.responses)
    detail = {
        **request_out(request, show_phone=user is not None or manager),
        "can_manage": manager,
        "already_responded": responded,
        "can_respond": bool(
            donor
            and not responded
            and request.status == "open"
            and request.requester_id != user.id
            and donor.blood_group in service.CAN_RECEIVE_FROM[request.blood_group]
            and service.next_eligible_date(donor) is None
        ),
    }
    if manager:
        detail["notifications"] = [
            {"donor_name": n.donor.user.name, "blood_group": n.donor.blood_group,
             "status": n.status, "detail": n.detail}
            for n in request.notifications
        ]
        detail["responses"] = [
            {"donor_name": r.donor.user.name, "blood_group": r.donor.blood_group, "phone": r.donor.phone,
             "message": r.message, "created_at": r.created_at}
            for r in request.responses
        ]
    return detail


@router.patch("/blood-requests/{request_id}/status", response_model=schemas.RequestOut, tags=["Blood Requests"])
def change_request_status(
    request_id: int,
    data: schemas.StatusIn,
    x_manage_code: str | None = Header(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    request = find_request(db, request_id)
    if not can_manage(request, user, x_manage_code):
        raise HTTPException(403, "Only the person who posted this request can change it")
    request.status = data.status
    db.commit()
    return request_out(request, True)


@router.post("/blood-requests/{request_id}/notify", tags=["Blood Requests"],
             dependencies=[Depends(RateLimit(5, 600))])
def notify_more_donors(
    request_id: int,
    background: BackgroundTasks,
    x_manage_code: str | None = Header(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """E-mails suitable donors who have not been notified yet, and retries failed e-mails."""
    request = find_request(db, request_id)
    if not can_manage(request, user, x_manage_code):
        raise HTTPException(403, "Only the person who posted this request can do this")
    if request.status != "open":
        raise HTTPException(400, "This request is closed")
    retry = [n for n in request.notifications if n.status in ("failed", "skipped")]
    for note in retry:
        note.status, note.detail = "queued", ""
    added = service.queue_notifications(db, request)
    db.commit()
    background.add_task(service.send_notifications, request.id)
    return {"new_donors": added, "retried": len(retry)}


@router.post("/blood-requests/{request_id}/responses", status_code=201, tags=["Blood Requests"])
def respond_to_request(
    request_id: int,
    data: schemas.RespondIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """A suitable donor tells the requester that they can donate."""
    request = find_request(db, request_id)
    donor = my_donor(db, user)
    if donor is None:
        raise HTTPException(400, "Register as a donor first")
    if request.status != "open":
        raise HTTPException(400, "This request is closed")
    if request.requester_id == user.id:
        raise HTTPException(400, "You cannot respond to your own request")
    if donor.blood_group not in service.CAN_RECEIVE_FROM[request.blood_group]:
        raise HTTPException(400, f"{donor.blood_group} blood cannot be given to a {request.blood_group} patient")
    if service.next_eligible_date(donor):
        raise HTTPException(400, f"You can donate again on {service.next_eligible_date(donor)}")
    if any(r.donor_id == donor.id for r in request.responses):
        raise HTTPException(409, "You have already responded")
    request.responses.append(BloodResponse(donor_id=donor.id, message=data.message))
    db.commit()
    return {"message": "Thank you. The requester can now see your phone number."}
