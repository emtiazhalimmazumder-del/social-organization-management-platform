from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from ...schemas import District, Name, Phone

Category = Literal["clothes", "blankets", "shoes", "hygiene", "other"]
Condition = Literal["new", "used"]


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


def no_repeats(keys):
    seen = set()
    for key in keys:
        if key in seen:
            raise ValueError("List each item only once. Add the quantities together instead.")
        seen.add(key)


# ---------- collection points and item types ----------
class PointIn(BaseModel):
    name: text(2, 120)
    address: text(2, 200)
    district: District
    latitude: Latitude
    longitude: Longitude
    phone: Phone
    open_hours: text(0, 100) = ""
    is_active: bool = True


class PointOut(BaseModel):
    id: int
    name: str
    address: str
    district: str
    latitude: float
    longitude: float
    phone: str
    open_hours: str
    is_active: bool
    items_in_stock: int
    distance_km: float | None = None


class ItemTypeIn(BaseModel):
    category: Category
    name: text(2, 80)


class ItemTypeUpdate(BaseModel):
    name: text(2, 80) | None = None
    is_active: bool | None = None


class ItemTypeOut(BaseModel):
    id: int
    category: str
    name: str
    is_active: bool


# ---------- donation offers ----------
class OfferLineIn(BaseModel):
    item_type_id: int
    condition: Condition
    quantity: int = Field(ge=1, le=500)


class OfferIn(BaseModel):
    point_id: int
    campaign_id: int | None = None
    note: text(0, 300) = ""
    items: list[OfferLineIn] = Field(min_length=1, max_length=15)

    @field_validator("items")
    @classmethod
    def unique(cls, items):
        no_repeats((i.item_type_id, i.condition) for i in items)
        return items


class OfferLineOut(BaseModel):
    id: int
    item_type_id: int
    item_name: str
    category: str
    condition: str
    quantity: int
    received_quantity: int | None


class OfferOut(BaseModel):
    id: int
    donor_name: str
    point_id: int
    point_name: str
    campaign_id: int | None
    campaign_title: str | None
    note: str
    status: str
    created_at: datetime
    received_at: datetime | None
    items: list[OfferLineOut]
    mine: bool


class ReceivedLine(BaseModel):
    line_id: int
    received_quantity: int = Field(ge=0, le=10000)


class ReceiveIn(BaseModel):
    items: list[ReceivedLine] = Field(min_length=1)


# ---------- stock ----------
class StockOut(BaseModel):
    id: int
    point_id: int
    point_name: str
    item_type_id: int
    item_name: str
    category: str
    condition: str
    quantity: int
    low: bool


class MovementOut(BaseModel):
    id: int
    point_name: str
    item_name: str
    condition: str
    change: int
    reason: str
    note: str
    by: str | None
    created_at: datetime


class AdjustIn(BaseModel):
    point_id: int
    item_type_id: int
    condition: Condition
    change: int = Field(ge=-10000, le=10000)
    note: text(3, 200)

    @model_validator(mode="after")
    def not_zero(self):
        if self.change == 0:
            raise ValueError("The change cannot be zero")
        return self


# ---------- needs ----------
class NeedLineIn(BaseModel):
    item_type_id: int
    quantity: int = Field(ge=1, le=50)


class NeedIn(BaseModel):
    name: Name
    phone: Phone
    district: District
    address: text(2, 200)
    people_count: int = Field(default=1, ge=1, le=50)
    note: text(0, 300) = ""
    items: list[NeedLineIn] = Field(min_length=1, max_length=10)

    @field_validator("items")
    @classmethod
    def unique(cls, items):
        no_repeats(i.item_type_id for i in items)
        return items


class NeedLineOut(BaseModel):
    item_type_id: int
    item_name: str
    category: str
    quantity: int


class NeedOut(BaseModel):
    id: int
    name: str
    phone: str
    district: str
    address: str
    people_count: int
    note: str
    status: str
    response_note: str
    created_at: datetime
    closed_at: datetime | None
    items: list[NeedLineOut]
    mine: bool


class RejectIn(BaseModel):
    note: text(3, 200)


# ---------- distributions ----------
class DistLineIn(BaseModel):
    item_type_id: int
    condition: Condition
    quantity: int = Field(ge=1, le=500)


class DistributionIn(BaseModel):
    point_id: int
    need_id: int | None = None
    beneficiary_name: Name
    beneficiary_phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^(\+?[0-9 \-]{6,18})?$")] = ""
    people_count: int = Field(default=1, ge=1, le=50)
    note: text(0, 300) = ""
    items: list[DistLineIn] = Field(min_length=1, max_length=15)

    @field_validator("items")
    @classmethod
    def unique(cls, items):
        no_repeats((i.item_type_id, i.condition) for i in items)
        return items


class DistLineOut(BaseModel):
    item_name: str
    category: str
    condition: str
    quantity: int


class DistributionOut(BaseModel):
    id: int
    point_id: int
    point_name: str
    need_id: int | None
    beneficiary_name: str
    beneficiary_phone: str
    people_count: int
    note: str
    by: str | None
    created_at: datetime
    items: list[DistLineOut]
