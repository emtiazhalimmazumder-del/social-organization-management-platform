from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

CATEGORIES = ["law", "health", "education", "rights", "support", "families", "reporting"]
KINDS = ["emergency", "helpline", "legal_aid", "child_protection", "health", "counselling", "shelter", "local_office", "other"]
AUDIENCES = ["young_woman", "young_man", "parent", "teacher_or_leader", "friend", "other"]
Category = Literal["law", "health", "education", "rights", "support", "families", "reporting"]
Kind = Literal["emergency", "helpline", "legal_aid", "child_protection", "health", "counselling", "shelter", "local_office", "other"]
Audience = Literal["young_woman", "young_man", "parent", "teacher_or_leader", "friend", "other"]


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


class ArticleIn(BaseModel):
    title: text(5, 150)
    category: Category
    audience: text(0, 100) = "all"
    summary: text(10, 300)
    body: text(30, 8000)
    is_published: bool = True

    @field_validator("audience")
    @classmethod
    def known_audiences(cls, value):
        parts = [p.strip() for p in (value or "all").split(",") if p.strip()]
        if not parts or any(p not in AUDIENCES + ["all"] for p in parts):
            raise ValueError("Audience must be 'all' or a list of: " + ", ".join(AUDIENCES))
        return ",".join(parts)


class ArticleBrief(BaseModel):
    id: int
    title: str
    category: str
    audience: str
    summary: str
    is_published: bool
    updated_at: datetime


class ArticleOut(ArticleBrief):
    body: str


class ResourceIn(BaseModel):
    name: text(3, 120)
    kind: Kind
    description: text(10, 400)
    phone: text(0, 30) = ""
    website: text(0, 200) = ""
    area: text(2, 100) = "Whole of Bangladesh"
    hours: text(0, 60) = ""
    is_active: bool = True

    @field_validator("phone")
    @classmethod
    def phone_shape(cls, value):
        if value and not all(c.isdigit() or c in " +-()" for c in value):
            raise ValueError("A phone number can only have digits, spaces, + - and brackets")
        return value

    @field_validator("website")
    @classmethod
    def web_address(cls, value):
        if value and not value.lower().startswith(("https://", "http://")):
            raise ValueError("The website must start with https:// or http://")
        return value


class ResourceOut(BaseModel):
    id: int
    name: str
    kind: str
    description: str
    phone: str
    website: str
    area: str
    hours: str
    is_verified: bool
    verified_at: datetime | None
    is_active: bool


# ---------- AI features: nothing here is stored ----------
class PersonalizeIn(BaseModel):
    audience: Audience
    question: text(0, 500) = ""


class FindHelpIn(BaseModel):
    need: text(5, 500)
    district: text(0, 50) = ""


class ArticlePick(BaseModel):
    article: ArticleBrief
    reason: str


class PersonalizeOut(BaseModel):
    message: str | None
    picks: list[ArticlePick]
    ai_used: bool
    note: str | None = None


class ResourcePick(BaseModel):
    resource: ResourceOut
    reason: str


class FindHelpOut(BaseModel):
    urgent: bool
    message: str | None
    emergency: list[ResourceOut]  # always included, whatever the AI says
    picks: list[ResourcePick]
    ai_used: bool
    note: str | None = None


# ---------- what the AI must answer ----------
class AIArticlePick(BaseModel):
    article_id: int
    reason: text(1, 300)


class AIPersonalized(BaseModel):
    message: text(0, 900) = ""
    articles: list[AIArticlePick] = Field(max_length=10)


class AIResourcePick(BaseModel):
    resource_id: int
    reason: text(1, 300)


class AIHelp(BaseModel):
    message: text(0, 700) = ""
    resources: list[AIResourcePick] = Field(max_length=10)
