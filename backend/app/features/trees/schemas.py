from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


TreeStatus = Literal["alive", "needs_care", "dead"]


class CampaignIn(BaseModel):
    title: text(3, 120)
    description: text(0, 1500) = ""
    location: text(0, 200) = ""
    target_trees: int = Field(ge=1, le=10000000)
    start_date: date
    end_date: date | None = None
    status: Literal["active", "closed"] = "active"

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.start_date.year < 2000:
            raise ValueError("The start date looks wrong")
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("The end date cannot be before the start date")
        return self


class CampaignOut(BaseModel):
    id: int
    title: str
    description: str
    location: str
    target_trees: int
    start_date: date
    end_date: date | None
    status: str
    planted_trees: int
    percent: int
    planters: int
    members: int
    alive_percent: int | None  # share of planted trees last reported alive
    joined: bool
    is_open: bool  # active and within its dates


class TreeIn(BaseModel):
    """Details sent with the photo when registering trees."""
    campaign_id: int
    species: text(2, 100)
    quantity: int = Field(default=1, ge=1, le=100)
    planted_on: date
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    notes: text(0, 300) = ""
    ai_species: text(0, 100) | None = None
    ai_confidence: Literal["low", "medium", "high"] | None = None

    @field_validator("planted_on")
    @classmethod
    def not_future(cls, value):
        if value > date.today():
            raise ValueError("The planting date cannot be in the future")
        if value.year < 2000:
            raise ValueError("The planting date looks wrong")
        return value

    @model_validator(mode="after")
    def both_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Give both latitude and longitude, or neither")
        return self


class CheckOut(BaseModel):
    id: int
    status: str
    note: str
    photo_url: str | None
    created_at: datetime


class TreeOut(BaseModel):
    id: int
    campaign_id: int
    campaign_title: str | None = None
    user_id: int
    user_name: str
    species: str
    ai_species: str | None
    ai_confidence: str | None
    quantity: int
    planted_on: date
    latitude: float | None
    longitude: float | None
    notes: str
    photo_url: str
    status: str
    created_at: datetime
    mine: bool
    checks: list[CheckOut] = []


class Identification(BaseModel):
    """What Gemini must answer about a photo. Anything else is rejected."""
    is_tree: bool
    common_name: text(0, 100) = ""
    scientific_name: text(0, 120) = ""
    confidence: Literal["low", "medium", "high"] = "low"
    notes: text(0, 300) = ""


class IdentifyOut(BaseModel):
    is_tree: bool
    common_name: str
    scientific_name: str
    confidence: str
    notes: str


class Leader(BaseModel):
    rank: int
    name: str
    trees: int
    is_me: bool


class SpeciesCount(BaseModel):
    species: str
    trees: int
