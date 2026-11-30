"""Request and response shapes shared by all features."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from .core.geo import DISTRICTS


def _check_district(value: str) -> str:
    if value not in DISTRICTS:
        raise ValueError("Choose a district from the list")
    return value


District = Annotated[str, AfterValidator(_check_district)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 \-]{6,18}$")]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=72)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterIn(BaseModel):
    name: Name
    email: EmailStr
    phone: Phone
    district: District
    password: NewPassword


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=72)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=72)
    new_password: NewPassword


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(max_length=500)
    new_password: NewPassword


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=72)


class MessageOut(BaseModel):
    message: str


class ProfileUpdate(BaseModel):
    name: Name
    phone: Phone
    district: District


class UserOut(ORMModel):
    id: int
    name: str
    email: str
    phone: str
    district: str
    role: str
    is_volunteer: bool
    created_at: datetime


class TokenOut(BaseModel):
    token: str
    user: UserOut


class UserAdminUpdate(BaseModel):
    is_volunteer: bool | None = None
    role: Literal["member", "admin"] | None = None
