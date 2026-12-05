from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

Category = Literal["education", "health", "food", "relief", "environment", "other"]
Method = Literal["bkash", "nagad", "rocket", "bank", "cash"]
Text = Annotated[str, StringConstraints(strip_whitespace=True)]


def _not_past(value: date | None) -> date | None:
    if value and value < date.today():
        raise ValueError("The deadline cannot be in the past")
    return value


class CampaignIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]
    category: Category
    goal_amount: int = Field(ge=500, le=100_000_000)
    deadline: Annotated[date | None, AfterValidator(_not_past)] = None
    payment_info: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]


class CampaignStatusIn(BaseModel):
    status: Literal["active", "closed"]


class RecentDonor(BaseModel):
    name: str
    amount: int
    message: str
    created_at: datetime


class CampaignOut(BaseModel):
    id: int
    title: str
    description: str
    category: str
    goal_amount: int
    raised_amount: int
    donations_count: int
    percent: int  # can be above 100 when the goal is exceeded
    deadline: date | None
    days_left: int | None
    status: str
    is_open: bool
    payment_info: str
    created_at: datetime


class CampaignDetail(CampaignOut):
    recent_donors: list[RecentDonor]


class DonationIn(BaseModel):
    amount: int = Field(ge=10, le=1_000_000)
    method: Method
    transaction_ref: Annotated[str | None, StringConstraints(strip_whitespace=True, min_length=4, max_length=60,
                                                             pattern=r"^[A-Za-z0-9 _\-./]+$")] = None
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    is_anonymous: bool = False

    @model_validator(mode="after")
    def reference_needed(self):
        if self.method != "cash" and not self.transaction_ref:
            raise ValueError("Enter the transaction ID of your payment")
        return self


class DonationOut(BaseModel):
    id: int
    campaign_id: int
    campaign_title: str
    donor_name: str
    is_anonymous: bool
    amount: int
    method: str
    transaction_ref: str | None
    message: str
    status: str
    admin_note: str
    created_at: datetime
    decided_at: datetime | None
    receipt_no: str | None  # only for confirmed donations


class DonationAdminOut(DonationOut):
    donor_email: str | None
    donor_phone: str | None


class DecisionIn(BaseModel):
    status: Literal["confirmed", "rejected"]
    admin_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""

    @model_validator(mode="after")
    def reason_needed(self):
        if self.status == "rejected" and not self.admin_note:
            raise ValueError("Write the reason for rejecting this donation")
        return self
