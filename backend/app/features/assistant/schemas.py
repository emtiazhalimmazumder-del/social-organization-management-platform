from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


KINDS = ["about", "procedure", "faq", "contact"]


class EntryIn(BaseModel):
    kind: Literal["about", "procedure", "faq", "contact"]
    title: text(3, 120)
    content: text(10, 2000)
    sort_order: int = Field(default=100, ge=0, le=10000)
    is_active: bool = True


class EntryOut(EntryIn):
    id: int
    updated_at: datetime


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    text: text(1, 1200)


class ChatIn(BaseModel):
    message: text(2, 500)
    history: list[Turn] = Field(default=[], max_length=8)  # the earlier turns, kept in the browser, never stored here


class PageLink(BaseModel):
    title: str
    url: str


class ChatOut(BaseModel):
    answer: str
    pages: list[PageLink]
    ai_used: bool
    note: str | None = None


class AIAnswer(BaseModel):
    """What Gemini must answer. Anything else is rejected."""
    answer: text(1, 1400)
    pages: list[str] = Field(default=[], max_length=6)
