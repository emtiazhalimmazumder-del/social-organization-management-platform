from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.database import Base
from ...models import User

ACTIVE = ("open", "responding")


class SosAlert(Base):
    __tablename__ = "sos_alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    emergency_type: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(String(500), default="")
    phone: Mapped[str] = mapped_column(String(20))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    location_note: Mapped[str] = mapped_column(String(200), default="")
    district: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()
    responders: Mapped[list["SosResponder"]] = relationship(
        cascade="all, delete-orphan", order_by="SosResponder.id"
    )
    updates: Mapped[list["SosUpdate"]] = relationship(cascade="all, delete-orphan", order_by="SosUpdate.id")
    notifications: Mapped[list["SosNotification"]] = relationship(
        cascade="all, delete-orphan", order_by="SosNotification.id"
    )


class SosResponder(Base):
    __tablename__ = "sos_responders"
    __table_args__ = (UniqueConstraint("alert_id", "volunteer_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("sos_alerts.id", ondelete="CASCADE"))
    volunteer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(12), default="on_the_way")  # on_the_way | arrived
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    volunteer: Mapped[User] = relationship()


class SosUpdate(Base):
    """One line of the coordination timeline."""

    __tablename__ = "sos_updates"

    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("sos_alerts.id", ondelete="CASCADE"))
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    message: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    author: Mapped[User] = relationship()


class SosNotification(Base):
    __tablename__ = "sos_notifications"
    __table_args__ = (UniqueConstraint("alert_id", "volunteer_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("sos_alerts.id", ondelete="CASCADE"))
    volunteer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued | sent | failed | skipped
    detail: Mapped[str] = mapped_column(String(250), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    volunteer: Mapped[User] = relationship()
