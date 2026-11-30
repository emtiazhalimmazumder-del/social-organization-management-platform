from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from ...schemas import District, Phone
from ..shelters.schemas import ShelterOut

EmergencyType = Literal["medical", "fire", "flood", "accident", "violence", "other"]


class SosIn(BaseModel):
    emergency_type: EmergencyType
    phone: Phone
    district: District
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
    location_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""


class SosOut(BaseModel):
    id: int
    name: str
    phone: str
    emergency_type: str
    message: str
    latitude: float
    longitude: float
    location_note: str
    district: str
    status: str
    created_at: datetime
    closed_at: datetime | None
    responder_count: int
    notified_count: int
    mine: bool


class SosCreated(SosOut):
    email_configured: bool


class ResponderOut(BaseModel):
    name: str
    phone: str
    status: str
    created_at: datetime


class UpdateOut(BaseModel):
    author: str
    message: str
    created_at: datetime


class NotificationOut(BaseModel):
    volunteer_name: str
    status: str
    detail: str


class SosDetail(SosOut):
    responders: list[ResponderOut]
    updates: list[UpdateOut]
    notifications: list[NotificationOut]
    nearby_shelters: list[ShelterOut]
    my_response: str | None
    can_respond: bool
    can_post_update: bool
    can_resolve: bool
    can_cancel: bool


class UpdateIn(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class StatusIn(BaseModel):
    status: Literal["resolved", "cancelled"]


class ArrivedIn(BaseModel):
    status: Literal["arrived"]
