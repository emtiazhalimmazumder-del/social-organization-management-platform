from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, field_validator, model_validator

SUBJECTS = ["Mathematics", "English", "Bangla", "Science", "ICT", "Social Studies", "General"]
Subject = Literal["Mathematics", "English", "Bangla", "Science", "ICT", "Social Studies", "General"]
Level = Literal["primary", "secondary", "higher_secondary", "general"]


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


# ---------- materials ----------
class MaterialIn(BaseModel):
    title: text(3, 150)
    subject: Subject
    level: Level = "general"
    kind: Literal["digital", "physical"]
    description: text(0, 500) = ""
    url: text(0, 500) | None = None
    topics: text(0, 200) = ""
    copies_total: int = Field(default=0, ge=0, le=10000)
    is_active: bool = True

    @field_validator("url")
    @classmethod
    def web_address(cls, value):
        if value and not value.lower().startswith(("https://", "http://")):
            raise ValueError("The link must start with https:// or http://")
        return value or None

    @model_validator(mode="after")
    def kind_rules(self):
        if self.kind == "digital":
            if not self.url:
                raise ValueError("A digital material needs a link")
            self.copies_total = 0
        elif self.copies_total < 1:
            raise ValueError("A physical material needs at least one copy")
        return self


class MaterialOut(BaseModel):
    id: int
    title: str
    subject: str
    level: str
    kind: str
    description: str
    url: str | None
    topics: str
    copies_total: int
    copies_available: int
    is_active: bool
    my_request: str | None = None  # the logged-in member's active request for this material


class MaterialRequestOut(BaseModel):
    id: int
    material_id: int
    material_title: str
    user_name: str
    user_phone: str | None  # staff only
    status: str
    created_at: datetime
    handled_at: datetime | None
    mine: bool


class MaterialRequestUpdate(BaseModel):
    status: Literal["handed_over", "cancelled"]


# ---------- events ----------
class EventIn(BaseModel):
    kind: Literal["seminar", "competition"]
    title: text(3, 150)
    description: text(0, 1000) = ""
    starts_at: AwareDatetime
    venue: text(2, 200)
    capacity: int = Field(default=0, ge=0, le=10000)

    @field_validator("starts_at")
    @classmethod
    def in_future(cls, value):
        if value < datetime.now(timezone.utc):
            raise ValueError("The start time cannot be in the past")
        return value


class ResultOut(BaseModel):
    rank: int
    name: str
    score: int | None


class EventOut(BaseModel):
    id: int
    kind: str
    title: str
    description: str
    starts_at: datetime
    venue: str
    capacity: int
    status: str
    registered_count: int
    spots_left: int | None
    is_past: bool
    registered: bool  # the logged-in member is registered
    has_results: bool


class EventDetail(EventOut):
    results: list[ResultOut]


class RegistrationOut(BaseModel):
    user_id: int
    name: str
    phone: str
    email: str
    created_at: datetime
    rank: int | None
    score: int | None


class ResultLine(BaseModel):
    user_id: int
    rank: int = Field(ge=1, le=10000)
    score: int | None = Field(default=None, ge=0, le=100000)


class ResultsIn(BaseModel):
    results: list[ResultLine] = Field(min_length=1, max_length=500)


# ---------- quizzes ----------
class QuizGenerateIn(BaseModel):
    subject: Subject
    topic: text(2, 100)
    level: Level = "secondary"
    count: int = Field(default=5, ge=3, le=10)


class GeneratedQuestion(BaseModel):
    """What the AI must return for one question. Anything else is rejected."""
    question: text(5, 500)
    options: list[text(1, 200)] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: text(0, 800) = ""
    topic: text(0, 100) = ""


class GeneratedQuiz(BaseModel):
    title: text(3, 150)
    questions: list[GeneratedQuestion] = Field(min_length=1, max_length=12)


class QuizOut(BaseModel):
    id: int
    title: str
    subject: str
    topic: str
    level: str
    source: str
    question_count: int
    created_at: datetime
    attempts: int = 0
    best_percent: int | None = None


class PlayQuestion(BaseModel):
    position: int
    text: str
    options: list[str]


class QuizDetail(QuizOut):
    questions: list[PlayQuestion]


class AttemptIn(BaseModel):
    answers: list[int | None] = Field(min_length=1, max_length=20)

    @field_validator("answers")
    @classmethod
    def valid_choices(cls, answers):
        if any(a is not None and not 0 <= a <= 3 for a in answers):
            raise ValueError("Each answer must be option 0 to 3, or empty")
        return answers


class ReviewLine(BaseModel):
    position: int
    text: str
    options: list[str]
    chosen: int | None
    correct_index: int
    is_correct: bool
    explanation: str


class AttemptResult(BaseModel):
    id: int
    quiz_id: int
    quiz_title: str
    score: int
    total: int
    percent: int
    created_at: datetime
    review: list[ReviewLine]


class AttemptBrief(BaseModel):
    id: int
    quiz_id: int
    quiz_title: str
    subject: str
    score: int
    total: int
    percent: int
    created_at: datetime


class ExplainIn(BaseModel):
    position: int = Field(ge=0, le=50)


class ExplainOut(BaseModel):
    text: str
    ai_used: bool


class TopicStat(BaseModel):
    subject: str
    topic: str
    correct: int
    total: int
    percent: int


class Performance(BaseModel):
    attempts: int
    average_percent: int | None
    by_subject: list[dict]
    by_topic: list[TopicStat]


class Recommendation(BaseModel):
    weak_topics: list[TopicStat]
    materials: list[MaterialOut]
    tips: str | None
    ai_used: bool
    note: str | None = None
