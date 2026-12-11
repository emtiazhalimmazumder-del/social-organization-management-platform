from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ...core.database import get_db
from ...core.deps import get_current_user, get_optional_user, require_admin
from ...core.ratelimit import RateLimit
from ...models import User
from . import schemas, service
from .models import ChatMember, ChatMessage, ChatRoom, HourLog, VolEvent, VolRegistration, VolunteerProfile

router = APIRouter(prefix="/volunteering")


def staff_only(user: User = Depends(get_current_user)) -> User:
    if not service.is_staff(user):
        raise HTTPException(403, "Only volunteers and admins can do this")
    return user


# ================= Profile =================
@router.get("/profile", response_model=schemas.ProfileOut, tags=["Volunteer profile"])
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.profile_out(db.get(VolunteerProfile, user.id))


@router.put("/profile", response_model=schemas.ProfileOut, tags=["Volunteer profile"])
def save_profile(data: schemas.ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.get(VolunteerProfile, user.id) or VolunteerProfile(user_id=user.id)
    for key, value in data.model_dump().items():
        setattr(profile, key, value)
    db.add(profile)
    db.commit()
    return service.profile_out(profile)


# ================= Events =================
def load_events(query):
    return query.options(selectinload(VolEvent.registrations))


def find_event(db: Session, event_id: int, lock: bool = False) -> VolEvent:
    query = load_events(select(VolEvent).where(VolEvent.id == event_id))
    if lock:
        query = query.with_for_update(of=VolEvent)
    event = db.scalar(query)
    if event is None:
        raise HTTPException(404, "Activity not found")
    return event


def event_room(db: Session, event_id: int) -> ChatRoom | None:
    return db.scalar(select(ChatRoom).where(ChatRoom.event_id == event_id))


def shown(db: Session, events: list[VolEvent], user: User | None) -> list[dict]:
    """Event rooms are only pointed out to people who are in them."""
    rooms = {}
    if user and events:
        rows = db.execute(select(ChatRoom.event_id, ChatRoom.id).join(ChatMember, ChatMember.room_id == ChatRoom.id)
                          .where(ChatRoom.event_id.in_([e.id for e in events]), ChatMember.user_id == user.id))
        rooms = dict(rows.all())
    return [service.event_out(e, user, rooms.get(e.id)) for e in events]


@router.get("/events", response_model=list[schemas.EventOut], tags=["Volunteer activities"])
def list_events(category: str = "", when: str = "upcoming", user: User | None = Depends(get_optional_user),
                db: Session = Depends(get_db)):
    query = load_events(select(VolEvent)).limit(100)
    now = service.utcnow()
    if when == "upcoming":
        query = query.where(VolEvent.starts_at >= now).order_by(VolEvent.starts_at)
    elif when == "past":
        query = query.where(VolEvent.starts_at < now).order_by(VolEvent.starts_at.desc())
    else:
        query = query.order_by(VolEvent.starts_at.desc())
    if category:
        query = query.where(VolEvent.category == category)
    return shown(db, list(db.scalars(query)), user)


@router.get("/events/{event_id}", response_model=schemas.EventOut, tags=["Volunteer activities"])
def get_event(event_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    return shown(db, [find_event(db, event_id)], user)[0]


@router.post("/events", response_model=schemas.EventOut, status_code=201, tags=["Volunteer activities"])
def create_event(data: schemas.EventIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    event = VolEvent(**data.model_dump(), created_by=admin.id)
    db.add(event)
    db.flush()
    db.add(ChatRoom(name=f"{event.title}"[:80], description="Chat for the people registered for this activity.", kind="event",
                    event_id=event.id, created_by=admin.id))
    db.commit()
    return shown(db, [find_event(db, event.id)], admin)[0]


@router.put("/events/{event_id}", response_model=schemas.EventOut, tags=["Volunteer activities"])
def update_event(event_id: int, data: schemas.EventIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    event = find_event(db, event_id, lock=True)
    if data.capacity and data.capacity < len(event.registrations):
        raise HTTPException(409, f"{len(event.registrations)} people are already registered, so the capacity cannot be lower")
    for key, value in data.model_dump().items():
        setattr(event, key, value)
    room = event_room(db, event_id)
    if room:
        room.name = event.title[:80]
    db.commit()
    return shown(db, [find_event(db, event_id)], admin)[0]


@router.post("/events/{event_id}/cancel", response_model=schemas.EventOut, tags=["Volunteer activities"])
def cancel_event(event_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    event = find_event(db, event_id)
    event.status = "cancelled"
    db.commit()
    return shown(db, [find_event(db, event_id)], admin)[0]


@router.post("/events/{event_id}/register", response_model=schemas.EventOut, status_code=201, tags=["Volunteer activities"],
             dependencies=[Depends(RateLimit(30, 600))])
def register(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    event = find_event(db, event_id, lock=True)  # locked, so the last spot cannot be taken twice
    if event.status != "scheduled" or event.starts_at < service.utcnow():
        raise HTTPException(400, "Registration is closed for this activity")
    if any(r.user_id == user.id for r in event.registrations):
        raise HTTPException(409, "You are already registered")
    if event.capacity and len(event.registrations) >= event.capacity:
        raise HTTPException(409, "This activity is full")
    event.registrations.append(VolRegistration(user_id=user.id, user_name=user.name))
    room = event_room(db, event_id)
    if room and not any(m.user_id == user.id for m in room.members):
        room.members.append(ChatMember(user_id=user.id))
    db.commit()
    return shown(db, [find_event(db, event_id)], user)[0]


@router.delete("/events/{event_id}/register", response_model=schemas.EventOut, tags=["Volunteer activities"])
def unregister(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    event = find_event(db, event_id, lock=True)
    mine = next((r for r in event.registrations if r.user_id == user.id), None)
    if mine is None:
        raise HTTPException(404, "You are not registered")
    if event.starts_at < service.utcnow():
        raise HTTPException(400, "This activity has already started")
    event.registrations.remove(mine)
    room = event_room(db, event_id)
    if room:
        room.members[:] = [m for m in room.members if m.user_id != user.id]
    db.commit()
    return shown(db, [find_event(db, event_id)], user)[0]


@router.get("/events/{event_id}/registrations", response_model=list[schemas.RegistrationOut], tags=["Volunteer activities"])
def list_registrations(event_id: int, _: User = Depends(staff_only), db: Session = Depends(get_db)):
    rows = db.execute(select(VolRegistration, User.phone, User.email).outerjoin(User, VolRegistration.user_id == User.id)
                      .where(VolRegistration.event_id == event_id).order_by(VolRegistration.id))
    return [{"user_id": r.user_id, "name": r.user_name, "phone": phone or "", "email": email or "", "created_at": r.created_at,
             "attended": r.attended} for r, phone, email in rows]


@router.put("/events/{event_id}/attendance", response_model=list[schemas.RegistrationOut], tags=["Volunteer activities"])
def mark_attendance(event_id: int, data: schemas.AttendanceIn, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    """Lists who came. Each person gets approved volunteer hours, by default the length of the activity."""
    event = find_event(db, event_id, lock=True)
    if event.status != "scheduled":
        raise HTTPException(400, "This activity was cancelled")
    if event.starts_at > service.utcnow():
        raise HTTPException(400, "The activity has not started yet")
    present = {a.user_id: a for a in data.attendees}
    if len(present) != len(data.attendees):
        raise HTTPException(422, "A person is listed twice")
    if staff.id in present:
        raise HTTPException(403, "You cannot mark your own attendance. Ask another volunteer or an admin.")
    registered = {r.user_id: r for r in event.registrations}
    unknown = [uid for uid in present if uid not in registered]
    if unknown:
        raise HTTPException(422, "These people are not registered for this activity: " + ", ".join(map(str, unknown)))
    logs = {log.user_id: log for log in db.scalars(select(HourLog).where(HourLog.event_id == event_id, HourLog.source == "attendance"))}
    now = service.utcnow()
    for uid, registration in registered.items():
        registration.attended = uid in present
        log = logs.get(uid)
        if uid in present:
            hours = present[uid].hours or event.duration_hours
            if log is None:
                db.add(HourLog(user_id=uid, event_id=event_id, hours=hours, work_date=event.starts_at.date(),
                               description=f"Volunteered at: {event.title}"[:300], source="attendance", status="approved",
                               decided_by=staff.id, decided_at=now))
            else:
                log.hours, log.decided_by, log.decided_at, log.status = hours, staff.id, now, "approved"
        elif log is not None:
            db.delete(log)
    db.commit()
    return list_registrations(event_id, staff, db)


# ================= Hours =================
def titles(db: Session, logs: list[HourLog]) -> dict[int, str]:
    ids = {log.event_id for log in logs if log.event_id}
    return dict(db.execute(select(VolEvent.id, VolEvent.title).where(VolEvent.id.in_(ids))).all()) if ids else {}


@router.post("/hours", response_model=schemas.HourOut, status_code=201, tags=["Volunteer hours"],
             dependencies=[Depends(RateLimit(20, 600))])
def log_hours(data: schemas.HourIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Hours done outside an activity. They count after an admin approves them."""
    pending = db.scalar(select(func.count(HourLog.id)).where(HourLog.user_id == user.id, HourLog.status == "pending"))
    if pending >= 20:
        raise HTTPException(409, "You have 20 entries waiting for approval. Please wait for an admin to review them.")
    log = HourLog(user_id=user.id, hours=data.hours, work_date=data.work_date, description=data.description, source="manual")
    db.add(log)
    db.commit()
    return service.hour_out(log, None)


@router.get("/hours", response_model=list[schemas.HourOut], tags=["Volunteer hours"])
def my_hours(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    logs = list(db.scalars(select(HourLog).where(HourLog.user_id == user.id).order_by(HourLog.work_date.desc(), HourLog.id.desc()).limit(200)))
    names = titles(db, logs)
    return [service.hour_out(log, names.get(log.event_id)) for log in logs]


@router.get("/hours/summary", response_model=schemas.HourSummary, tags=["Volunteer hours"])
def my_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.hour_summary(db, user)


@router.get("/hours/review", response_model=list[schemas.HourOut], tags=["Volunteer hours"])
def review_hours(status: str = "pending", _: User = Depends(require_admin), db: Session = Depends(get_db)):
    query = (select(HourLog, User.name).outerjoin(User, HourLog.user_id == User.id).where(HourLog.source == "manual")
             .order_by(HourLog.id.desc()).limit(200))
    if status:
        query = query.where(HourLog.status == status)
    rows = db.execute(query).all()
    names = titles(db, [log for log, _ in rows])
    return [service.hour_out(log, names.get(log.event_id), name) for log, name in rows]


@router.patch("/hours/{hour_id}", response_model=schemas.HourOut, tags=["Volunteer hours"])
def decide_hours(hour_id: int, data: schemas.HourDecision, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    log = db.scalar(select(HourLog).where(HourLog.id == hour_id).with_for_update())
    if log is None or log.source != "manual":
        raise HTTPException(404, "Entry not found")
    if log.status != "pending":
        raise HTTPException(409, f"This entry is already {log.status}")
    if data.status == "rejected" and not data.admin_note:
        raise HTTPException(422, "Please write a short reason for rejecting")
    log.status, log.admin_note, log.decided_by, log.decided_at = data.status, data.admin_note or None, admin.id, service.utcnow()
    db.commit()
    return service.hour_out(log, None, db.get(User, log.user_id).name)


@router.delete("/hours/{hour_id}", status_code=204, tags=["Volunteer hours"])
def delete_hours(hour_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    log = db.get(HourLog, hour_id)
    if log is None or log.user_id != user.id:
        raise HTTPException(404, "Entry not found")
    if log.source != "manual" or log.status != "pending":
        raise HTTPException(409, "Only entries that are still waiting for approval can be removed")
    db.delete(log)
    db.commit()


@router.get("/leaderboard", response_model=list[schemas.LeaderRow], tags=["Volunteer hours"])
def get_leaderboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.leaderboard(db, user)


# ================= Group chat =================
def find_room(db: Session, room_id: int) -> ChatRoom:
    room = db.scalar(select(ChatRoom).where(ChatRoom.id == room_id).options(selectinload(ChatRoom.members)))
    if room is None:
        raise HTTPException(404, "Chat room not found")
    return room


def readable_room(db: Session, room_id: int, user: User) -> ChatRoom:
    """Group rooms can be read by joining. Event rooms only by the people registered, and by admins for moderation."""
    room = find_room(db, room_id)
    if not service.can_read_room(db, user, room):
        raise HTTPException(403, "Join this room first")
    return room


@router.get("/rooms", response_model=list[schemas.RoomOut], tags=["Group chat"])
def list_rooms(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rooms = db.scalars(select(ChatRoom).options(selectinload(ChatRoom.members)).order_by(ChatRoom.kind, ChatRoom.name))
    latest = dict(db.execute(select(ChatMessage.room_id, func.max(ChatMessage.created_at)).group_by(ChatMessage.room_id)).all())
    result = []
    for room in rooms:
        member = any(m.user_id == user.id for m in room.members)
        if room.kind == "event" and not member and user.role != "admin":  # admins see every room, for moderation
            continue
        result.append({"id": room.id, "name": room.name, "description": room.description, "kind": room.kind,
                       "member_count": len(room.members), "is_member": member, "last_message_at": latest.get(room.id)})
    return result


@router.post("/rooms", response_model=schemas.RoomOut, status_code=201, tags=["Group chat"])
def create_room(data: schemas.RoomIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    room = ChatRoom(name=data.name, description=data.description, kind="group", created_by=admin.id)
    room.members.append(ChatMember(user_id=admin.id))
    db.add(room)
    db.commit()
    return {"id": room.id, "name": room.name, "description": room.description, "kind": room.kind, "member_count": 1,
            "is_member": True, "last_message_at": None}


@router.delete("/rooms/{room_id}", status_code=204, tags=["Group chat"])
def delete_room(room_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    room = find_room(db, room_id)
    if room.kind != "group":
        raise HTTPException(400, "Activity rooms go away with their activity")
    db.delete(room)
    db.commit()


@router.post("/rooms/{room_id}/join", status_code=204, tags=["Group chat"])
def join_room(room_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    room = find_room(db, room_id)
    if room.kind != "group":
        raise HTTPException(400, "Register for the activity to join its chat")
    if not any(m.user_id == user.id for m in room.members):
        room.members.append(ChatMember(user_id=user.id))
        db.commit()


@router.post("/rooms/{room_id}/leave", status_code=204, tags=["Group chat"])
def leave_room(room_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    room = find_room(db, room_id)
    if room.kind != "group":
        raise HTTPException(400, "Cancel your registration to leave the chat of an activity")
    room.members[:] = [m for m in room.members if m.user_id != user.id]
    db.commit()


def message_out(message: ChatMessage, user: User) -> dict:
    return {"id": message.id, "user_id": message.user_id, "user_name": message.user_name, "body": message.body,
            "created_at": message.created_at, "mine": message.user_id == user.id}


@router.get("/rooms/{room_id}/messages", response_model=list[schemas.MessageOut], tags=["Group chat"])
def read_messages(room_id: int, after: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The last messages, or only those newer than `after`. The page asks every few seconds."""
    readable_room(db, room_id, user)
    query = select(ChatMessage).where(ChatMessage.room_id == room_id)
    if after:
        rows = db.scalars(query.where(ChatMessage.id > after).order_by(ChatMessage.id).limit(limit))
        return [message_out(m, user) for m in rows]
    rows = list(db.scalars(query.order_by(ChatMessage.id.desc()).limit(limit)))
    return [message_out(m, user) for m in reversed(rows)]


@router.post("/rooms/{room_id}/messages", response_model=schemas.MessageOut, status_code=201, tags=["Group chat"],
             dependencies=[Depends(RateLimit(40, 60))])
def send_message(room_id: int, data: schemas.MessageIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    room = find_room(db, room_id)
    if not any(m.user_id == user.id for m in room.members):
        raise HTTPException(403, "Join this room first")
    message = ChatMessage(room_id=room_id, user_id=user.id, user_name=user.name, body=data.body)
    db.add(message)
    db.commit()
    return message_out(message, user)


@router.delete("/messages/{message_id}", status_code=204, tags=["Group chat"])
def delete_message(message_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    message = db.get(ChatMessage, message_id)
    if message is None or not (message.user_id == user.id or user.role == "admin"):
        raise HTTPException(404, "Message not found")
    db.delete(message)
    db.commit()


# ================= AI suggestions =================
@router.post("/recommendations", response_model=schemas.Recommendation, tags=["Volunteer profile"],
             dependencies=[Depends(RateLimit(10, 600))])
def recommendations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Groq suggests activities that fit the member's interests and skills."""
    return service.recommend(db, user, db.get(VolunteerProfile, user.id))
