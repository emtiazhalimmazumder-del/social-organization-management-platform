from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from ...schemas import District, Name, Phone

BloodGroup = Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
Urgency = Literal["normal", "urgent", "critical"]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]


def _not_future(value: date | None) -> date | None:
    if value and value > date.today():
        raise ValueError("Last donation date cannot be in the future")
    return value


def _not_past(value: date) -> date:
    if value < date.today():
        raise ValueError("The needed-by date cannot be in the past")
    return value


class DonorIn(BaseModel):
    blood_group: BloodGroup
    district: District
    area: ShortText = ""
    phone: Phone
    available: bool = True
    last_donation_date: Annotated[date | None, AfterValidator(_not_future)] = None


class DonorOut(BaseModel):
    id: int
    name: str
    blood_group: str
    district: str
    area: str
    phone: str | None  # hidden from visitors who are not logged in
    available: bool
    eligible: bool
    next_eligible_date: date | None
    last_donation_date: date | None = None  # only returned to the donor


class RequestIn(BaseModel):
    requester_name: Name
    contact_phone: Phone
    blood_group: BloodGroup
    district: District
    hospital: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=150)]
    units: int = Field(default=1, ge=1, le=10)
    urgency: Urgency = "normal"
    needed_by: Annotated[date, AfterValidator(_not_past)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""


class RequestOut(BaseModel):
    id: int
    requester_name: str
    contact_phone: str | None
    blood_group: str
    district: str
    hospital: str
    units: int
    urgency: str
    needed_by: date
    note: str
    status: str
    created_at: datetime
    notified: int
    responders: int


class RequestCreated(RequestOut):
    manage_code: str
    email_configured: bool


class NotificationOut(BaseModel):
    donor_name: str
    blood_group: str
    status: str
    detail: str


class ResponseOut(BaseModel):
    donor_name: str
    blood_group: str
    phone: str
    message: str
    created_at: datetime


class RequestDetail(RequestOut):
    can_manage: bool
    can_respond: bool
    already_responded: bool
    notifications: list[NotificationOut] = []  # managers only
    responses: list[ResponseOut] = []  # managers only


class StatusIn(BaseModel):
    status: Literal["open", "fulfilled", "cancelled"]


class RespondIn(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
