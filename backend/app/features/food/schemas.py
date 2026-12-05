from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator

from ...schemas import District, Phone

FoodType = Literal["cooked_meal", "bakery", "packaged", "fruits_vegetables", "drinks", "other"]
PickupStatus = Literal["accepted", "declined", "picked_up", "delivered", "failed", "cancelled"]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


# ---------- restaurants ----------
class RestaurantIn(BaseModel):
    name: text(2, 120)
    address: text(2, 200)
    district: District
    latitude: Latitude
    longitude: Longitude
    phone: Phone


class RestaurantOut(BaseModel):
    id: int
    name: str
    address: str
    district: str
    latitude: float
    longitude: float
    phone: str
    verified: bool
    status: str
    created_at: datetime


class RestaurantAdminOut(RestaurantOut):
    owner_name: str
    owner_email: str


class RestaurantAdminUpdate(BaseModel):
    verified: bool | None = None
    status: Literal["active", "suspended"] | None = None


class RestaurantBrief(BaseModel):
    id: int
    name: str
    address: str
    district: str
    latitude: float
    longitude: float
    phone: str | None  # shown to logged-in users only
    verified: bool


# ---------- listings ----------
class ListingIn(BaseModel):
    title: text(3, 120)
    description: text(0, 500) = ""
    food_type: FoodType
    portions_total: int = Field(ge=1, le=1000)
    ready_at: AwareDatetime | None = None
    expires_at: AwareDatetime
    pickup_note: text(0, 200) = ""

    @model_validator(mode="after")
    def check_times(self):
        now = datetime.now(timezone.utc)
        ready = self.ready_at or now
        if self.expires_at < now + timedelta(minutes=10):
            raise ValueError("The best-before time must be at least 10 minutes from now")
        if self.expires_at > now + timedelta(days=7):
            raise ValueError("The best-before time cannot be more than 7 days away")
        if ready > self.expires_at:
            raise ValueError("The food cannot be ready after its best-before time")
        self.ready_at = ready
        return self


class ListingOut(BaseModel):
    id: int
    title: str
    description: str
    food_type: str
    portions_total: int
    portions_available: int
    ready_at: datetime
    expires_at: datetime
    minutes_left: int | None
    pickup_note: str
    state: str  # available | claimed | expired | cancelled
    created_at: datetime
    restaurant: RestaurantBrief
    distance_km: float | None = None
    my_pickup: str | None = None  # the logged-in volunteer's active request, if any


class PickupBrief(BaseModel):
    id: int
    volunteer_name: str
    volunteer_phone: str | None
    portions: int
    status: str
    created_at: datetime


class ListingDetail(ListingOut):
    can_manage: bool
    can_request: bool
    notified_count: int | None = None
    pickups: list[PickupBrief] = []  # owner and admin only


# ---------- pickups ----------
class PickupIn(BaseModel):
    portions: int = Field(ge=1, le=1000)


class PickupUpdate(BaseModel):
    status: PickupStatus
    note: text(0, 300) = ""
    delivered_to: text(2, 200) | None = None
    people_served: int | None = Field(default=None, ge=1, le=10000)
    shelter_id: int | None = None
    delivery_lat: Latitude | None = None
    delivery_lng: Longitude | None = None

    @model_validator(mode="after")
    def check_by_status(self):
        if self.status == "delivered" and (not self.delivered_to or not self.people_served):
            raise ValueError("Say where the food was delivered and how many people it served")
        if self.status == "failed" and not self.note:
            raise ValueError("Write why the delivery failed")
        if (self.delivery_lat is None) != (self.delivery_lng is None):
            raise ValueError("Give both latitude and longitude, or neither")
        return self


class PickupOut(BaseModel):
    id: int
    listing_id: int
    listing_title: str
    restaurant_name: str
    restaurant_address: str
    restaurant_phone: str | None
    restaurant_latitude: float
    restaurant_longitude: float
    volunteer_name: str
    volunteer_phone: str | None
    portions: int
    status: str
    note: str
    created_at: datetime
    accepted_at: datetime | None
    picked_up_at: datetime | None
    delivered_at: datetime | None
    delivered_to: str | None
    people_served: int | None
    shelter_name: str | None
    expires_at: datetime
    as_volunteer: bool  # the logged-in user is the volunteer of this pickup
    as_owner: bool  # the pickup is for the logged-in user's restaurant
    actions: list[str]  # what the logged-in user may do next
