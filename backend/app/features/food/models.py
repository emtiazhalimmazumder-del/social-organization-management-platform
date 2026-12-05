from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.database import Base
from ...models import User
from ..shelters.models import Shelter  # module 1: shelters can be the place food is delivered to

ACTIVE_PICKUP = ("requested", "accepted", "picked_up")


class Restaurant(Base):
    __tablename__ = "food_restaurants"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(200))
    district: Mapped[str] = mapped_column(String(50), index=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    phone: Mapped[str] = mapped_column(String(20))
    verified: Mapped[bool] = mapped_column(Boolean, default=False)  # an admin has checked this restaurant
    status: Mapped[str] = mapped_column(String(10), default="active")  # active | suspended
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    owner: Mapped[User] = relationship()


class FoodListing(Base):
    __tablename__ = "food_listings"
    __table_args__ = (CheckConstraint("portions_available >= 0 AND portions_available <= portions_total"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("food_restaurants.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(500), default="")
    food_type: Mapped[str] = mapped_column(String(20), index=True)
    portions_total: Mapped[int] = mapped_column(Integer)
    portions_available: Mapped[int] = mapped_column(Integer)  # portions not yet reserved by a volunteer
    ready_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # best before
    pickup_note: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    restaurant: Mapped[Restaurant] = relationship()
    pickups: Mapped[list["PickupRequest"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", order_by="PickupRequest.id")
    notifications: Mapped[list["FoodNotification"]] = relationship(cascade="all, delete-orphan")


class PickupRequest(Base):
    """A volunteer's request to collect some portions, followed until the food is delivered."""

    __tablename__ = "food_pickups"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("food_listings.id", ondelete="CASCADE"), index=True)
    volunteer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    volunteer_name: Mapped[str] = mapped_column(String(100))  # kept for the records
    portions: Mapped[int] = mapped_column(Integer)
    # requested | accepted | declined | picked_up | delivered | failed | cancelled
    status: Mapped[str] = mapped_column(String(10), default="requested", index=True)
    note: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_to: Mapped[str | None] = mapped_column(String(200))
    people_served: Mapped[int | None] = mapped_column(Integer)
    shelter_id: Mapped[int | None] = mapped_column(ForeignKey("shelters.id", ondelete="SET NULL"))
    delivery_lat: Mapped[float | None] = mapped_column(Float)
    delivery_lng: Mapped[float | None] = mapped_column(Float)

    listing: Mapped[FoodListing] = relationship(back_populates="pickups")
    volunteer: Mapped[User | None] = relationship()
    shelter: Mapped[Shelter | None] = relationship()


class FoodNotification(Base):
    """An e-mail about a new listing, sent to a volunteer."""

    __tablename__ = "food_notifications"
    __table_args__ = (UniqueConstraint("listing_id", "volunteer_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("food_listings.id", ondelete="CASCADE"))
    volunteer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued | sent | failed | skipped
    detail: Mapped[str] = mapped_column(String(250), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    volunteer: Mapped[User] = relationship()
