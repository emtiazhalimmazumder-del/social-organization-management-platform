from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, field_validator

CATEGORIES = ["teaching", "health", "environment", "relief", "fundraising", "community", "other"]
Category = Literal["teaching", "health", "environment", "relief", "fundraising", "community", "other"]
HalfHours = Annotated[Decimal, Field(gt=0, le=24, max_digits=4, decimal_places=2)]


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


# ---------- profile ----------
class ProfileIn(BaseModel):
    interests: text(0, 300) = ""
    skills: text(0, 300) = ""
    availability: text(0, 100) = ""


class ProfileOut(ProfileIn):
    complete: bool


# ---------- events ----------
class EventIn(BaseModel):
    title: text(3, 150)
    description: text(0, 1000) = ""
    category: Category
    starts_at: AwareDatetime
    duration_hours: HalfHours = Decimal("2")
    venue: text(2, 200)
    capacity: int = Field(default=0, ge=0, le=10000)
    skills_needed: text(0, 200) = ""

    @field_validator("starts_at")
    @classmethod
    def in_future(cls, value):
        if value < datetime.now(timezone.utc):
            raise ValueError("The start time cannot be in the past")
        return value


class EventOut(BaseModel):
    id: int
    title: str
    description: str
    category: str
    starts_at: datetime
    duration_hours: float
    venue: str
    capacity: int
    skills_needed: str
    status: str
    registered_count: int
    spots_left: int | None
    is_past: bool
    registered: bool
    attended: bool
    room_id: int | None = None


class RegistrationOut(BaseModel):
    user_id: int
    name: str
    phone: str
    email: str
    created_at: datetime
    attended: bool


class AttendeeIn(BaseModel):
    user_id: int
    hours: HalfHours | None = None  # empty = the length of the event


class AttendanceIn(BaseModel):
    attendees: list[AttendeeIn] = Field(max_length=500)


# ---------- hours ----------
class HourIn(BaseModel):
    hours: HalfHours
    work_date: date
    description: text(3, 300)

    @field_validator("work_date")
    @classmethod
    def not_future(cls, value):
        if value > date.today():
            raise ValueError("The date cannot be in the future")
        return value


class HourDecision(BaseModel):
    status: Literal["approved", "rejected"]
    admin_note: text(0, 300) = ""


class HourOut(BaseModel):
    id: int
    user_name: str | None = None
    hours: float
    work_date: date
    description: str
    source: str
    status: str
    event_title: str | None
    admin_note: str | None
    created_at: datetime


class HourSummary(BaseModel):
    approved_hours: float
    pending_hours: float
    events_attended: int
    this_month_hours: float


class LeaderRow(BaseModel):
    rank: int
    name: str
    hours: float
    events: int
    is_me: bool


# ---------- chat ----------
class RoomIn(BaseModel):
    name: text(3, 80)
    description: text(0, 300) = ""


class RoomOut(BaseModel):
    id: int
    name: str
    description: str
    kind: str
    member_count: int
    is_member: bool
    last_message_at: datetime | None


class MessageIn(BaseModel):
    body: text(1, 1000)


class MessageOut(BaseModel):
    id: int
    user_id: int | None
    user_name: str
    body: str
    created_at: datetime
    mine: bool


# ---------- recommendations ----------
class Suggestion(BaseModel):
    event: EventOut
    reason: str


class Recommendation(BaseModel):
    items: list[Suggestion]
    ai_used: bool
    note: str | None = None
