"""Tables shared by all features."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from .core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(20))
    district: Mapped[str] = mapped_column(String(50))
    password_hash: Mapped[str] = mapped_column(String(200))
    # Raised when the password changes, so older logins and reset links stop working.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    role: Mapped[str] = mapped_column(String(10), default="member")  # member | admin
    is_volunteer: Mapped[bool] = mapped_column(Boolean, default=False)  # chosen by an admin
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
