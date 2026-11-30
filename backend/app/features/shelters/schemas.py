from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from ...schemas import District, Name, ORMModel, Phone

DisasterType = Literal["flood", "cyclone", "earthquake", "fire", "landslide", "other"]
AssistanceType = Literal["rescue", "medical", "food", "water", "shelter", "other"]
AssistanceStatus = Literal["pending", "assigned", "resolved", "cancelled"]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


class ShelterIn(BaseModel):
    name: text(2, 120)
    address: text(2, 200)
    district: District
    latitude: Latitude
    longitude: Longitude
    capacity: int = Field(gt=0, le=100000)
    occupancy: int = Field(default=0, ge=0)
    disaster_types: list[DisasterType] = Field(min_length=1)
    contact_phone: Phone
    facilities: text(0, 300) = ""
    status: Literal["open", "closed"] = "open"

    @model_validator(mode="after")
    def occupancy_fits(self):
        if self.occupancy > self.capacity:
            raise ValueError("Occupancy cannot be larger than capacity")
        return self


class ShelterOut(BaseModel):
    id: int
    name: str
    address: str
    district: str
    latitude: float
    longitude: float
    capacity: int
    occupancy: int
    available_space: int
    disaster_types: list[str]
    contact_phone: str
    facilities: str
    status: str
    distance_km: float | None = None


class AssistanceIn(BaseModel):
    name: Name
    phone: Phone
    assistance_type: AssistanceType
    people_count: int = Field(default=1, ge=1, le=500)
    latitude: Latitude
    longitude: Longitude
    description: text(0, 300) = ""


class AssistanceUpdate(BaseModel):
    status: AssistanceStatus | None = None
    shelter_id: int | None = None
    response_note: text(0, 300) | None = None


class ShelterBrief(BaseModel):
    id: int
    name: str
    contact_phone: str
    latitude: float
    longitude: float
    distance_km: float


class AssistanceOut(BaseModel):
    id: int
    name: str
    phone: str
    assistance_type: str
    people_count: int
    latitude: float
    longitude: float
    description: str
    status: str
    response_note: str
    created_at: datetime
    shelter: ShelterBrief | None
    mine: bool


class AlertIn(BaseModel):
    title: text(3, 120)
    message: text(5, 600)
    disaster_type: DisasterType
    severity: Literal["low", "medium", "high"]
    district: District | None = None
    expires_on: date | None = None

    @field_validator("expires_on")
    @classmethod
    def not_expired(cls, value):
        if value and value < date.today():
            raise ValueError("Expiry date cannot be in the past")
        return value


class AlertOut(ORMModel):
    id: int
    title: str
    message: str
    disaster_type: str
    severity: str
    district: str | None
    expires_on: date | None
    created_at: datetime
