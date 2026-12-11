from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

KINDS = ["handicraft", "skill_program", "other"]
EXPENSE_CATEGORIES = ["materials", "wages", "rent", "transport", "marketing", "equipment", "training", "other"]
PAYMENT_METHODS = ["cash", "bkash", "nagad", "bank", "other"]

Money = Annotated[Decimal, Field(gt=0, lt=Decimal("100000000"), max_digits=12, decimal_places=2)]


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


def not_future(value: date) -> date:
    if value > date.today():
        raise ValueError("The date cannot be in the future")
    if value.year < 2000:
        raise ValueError("The date looks wrong")
    return value


class ProjectIn(BaseModel):
    name: text(3, 120)
    kind: Literal["handicraft", "skill_program", "other"]
    description: text(0, 1000) = ""
    status: Literal["active", "paused", "closed"] = "active"
    start_date: date

    @field_validator("start_date")
    @classmethod
    def valid_start(cls, value):
        if value.year < 2000:
            raise ValueError("The date looks wrong")
        return value


class Totals(BaseModel):
    revenue: Decimal
    expenses: Decimal
    profit: Decimal
    margin_percent: float | None  # profit as a share of revenue; empty when nothing was sold


class ProjectOut(Totals):
    id: int
    name: str
    kind: str
    description: str
    status: str
    start_date: date
    sales_count: int


class ProductIn(BaseModel):
    name: text(2, 120)
    unit_price: Money
    stock: int | None = Field(default=None, ge=0, le=1000000)  # empty = not tracked
    is_active: bool = True


class ProductOut(BaseModel):
    id: int
    name: str
    unit_price: Decimal
    stock: int | None
    is_active: bool


class SaleIn(BaseModel):
    product_id: int | None = None
    item_name: text(2, 120) | None = None  # for items that are not in the product list, such as a course fee
    quantity: int = Field(default=1, ge=1, le=100000)
    unit_price: Money | None = None  # empty = the product's price; fill in to give a discount
    sale_date: date
    customer_name: text(0, 100) = ""
    payment_method: Literal["cash", "bkash", "nagad", "bank", "other"] = "cash"
    note: text(0, 300) = ""

    @field_validator("sale_date")
    @classmethod
    def valid_sale_date(cls, value):
        return not_future(value)

    @model_validator(mode="after")
    def what_was_sold(self):
        if self.product_id is None and not (self.item_name and self.unit_price):
            raise ValueError("Choose a product, or give the item name and price")
        return self


class SaleOut(BaseModel):
    id: int
    project_id: int
    item_name: str
    quantity: int
    unit_price: Decimal
    total: Decimal
    sale_date: date
    customer_name: str
    payment_method: str
    note: str
    status: str
    void_reason: str | None
    created_at: datetime


class ExpenseIn(BaseModel):
    category: Literal["materials", "wages", "rent", "transport", "marketing", "equipment", "training", "other"]
    description: text(3, 200)
    amount: Money
    expense_date: date

    @field_validator("expense_date")
    @classmethod
    def valid_expense_date(cls, value):
        return not_future(value)


class ExpenseOut(BaseModel):
    id: int
    project_id: int
    category: str
    description: str
    amount: Decimal
    expense_date: date
    status: str
    void_reason: str | None
    created_at: datetime


class VoidIn(BaseModel):
    reason: text(3, 300)


class MonthRow(Totals):
    month: str


class NameAmount(BaseModel):
    name: str
    amount: Decimal
    quantity: int = 0


class Report(Totals):
    sales_count: int
    expense_count: int
    by_month: list[MonthRow]
    expenses_by_category: list[NameAmount]
    top_items: list[NameAmount]
    by_payment_method: list[NameAmount]
