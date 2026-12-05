from datetime import datetime

from sqlalchemy import (Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.database import Base
from ...models import User
from ..campaigns.models import Campaign


class CollectionPoint(Base):
    __tablename__ = "collection_points"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(200))
    district: Mapped[str] = mapped_column(String(50), index=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    phone: Mapped[str] = mapped_column(String(20))
    open_hours: Mapped[str] = mapped_column(String(100), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ItemType(Base):
    """The kinds of things people can donate. Admins manage this list."""

    __tablename__ = "essential_item_types"
    __table_args__ = (UniqueConstraint("category", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(20), index=True)  # clothes | blankets | shoes | hygiene | other
    name: Mapped[str] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Stock(Base):
    """How many pieces of one item (new or used) a collection point holds right now."""

    __tablename__ = "essential_stock"
    __table_args__ = (
        UniqueConstraint("point_id", "item_type_id", "condition"),
        CheckConstraint("quantity >= 0"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("collection_points.id"), index=True)
    item_type_id: Mapped[int] = mapped_column(ForeignKey("essential_item_types.id"))
    condition: Mapped[str] = mapped_column(String(4))  # new | used
    quantity: Mapped[int] = mapped_column(Integer, default=0)

    point: Mapped[CollectionPoint] = relationship()
    item_type: Mapped[ItemType] = relationship()


class StockMovement(Base):
    """Every change of stock, so the inventory can always be explained."""

    __tablename__ = "essential_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("collection_points.id"), index=True)
    item_type_id: Mapped[int] = mapped_column(ForeignKey("essential_item_types.id"))
    condition: Mapped[str] = mapped_column(String(4))
    change: Mapped[int] = mapped_column(Integer)  # positive = stock in, negative = stock out
    reason: Mapped[str] = mapped_column(String(15))  # donation | distribution | adjustment
    note: Mapped[str] = mapped_column(String(200), default="")
    reference_id: Mapped[int | None] = mapped_column(Integer)  # the offer or distribution behind it
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    point: Mapped[CollectionPoint] = relationship()
    item_type: Mapped[ItemType] = relationship()


class DonationOffer(Base):
    """A donor's promise to bring items to a collection point."""

    __tablename__ = "essential_offers"

    id: Mapped[int] = mapped_column(primary_key=True)
    donor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    donor_name: Mapped[str] = mapped_column(String(100))
    point_id: Mapped[int] = mapped_column(ForeignKey("collection_points.id"), index=True)
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaigns.id", ondelete="SET NULL"))
    note: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(10), default="pledged", index=True)  # pledged | received | cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    point: Mapped[CollectionPoint] = relationship()
    campaign: Mapped[Campaign | None] = relationship()
    items: Mapped[list["OfferItem"]] = relationship(cascade="all, delete-orphan", order_by="OfferItem.id")


class OfferItem(Base):
    __tablename__ = "essential_offer_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("essential_offers.id", ondelete="CASCADE"))
    item_type_id: Mapped[int] = mapped_column(ForeignKey("essential_item_types.id"))
    condition: Mapped[str] = mapped_column(String(4))
    quantity: Mapped[int] = mapped_column(Integer)  # promised
    received_quantity: Mapped[int | None] = mapped_column(Integer)  # what really arrived

    item_type: Mapped[ItemType] = relationship()


class NeedRequest(Base):
    """A person asking for essentials."""

    __tablename__ = "essential_needs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(20))
    district: Mapped[str] = mapped_column(String(50), index=True)
    address: Mapped[str] = mapped_column(String(200))
    people_count: Mapped[int] = mapped_column(Integer, default=1)
    note: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # pending | fulfilled | rejected | cancelled
    response_note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    items: Mapped[list["NeedItem"]] = relationship(cascade="all, delete-orphan", order_by="NeedItem.id")


class NeedItem(Base):
    __tablename__ = "essential_need_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    need_id: Mapped[int] = mapped_column(ForeignKey("essential_needs.id", ondelete="CASCADE"))
    item_type_id: Mapped[int] = mapped_column(ForeignKey("essential_item_types.id"))
    quantity: Mapped[int] = mapped_column(Integer)

    item_type: Mapped[ItemType] = relationship()


class Distribution(Base):
    """Essentials handed out to a person or family in need."""

    __tablename__ = "essential_distributions"

    id: Mapped[int] = mapped_column(primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("collection_points.id"), index=True)
    need_id: Mapped[int | None] = mapped_column(ForeignKey("essential_needs.id", ondelete="SET NULL"))
    beneficiary_name: Mapped[str] = mapped_column(String(100))
    beneficiary_phone: Mapped[str] = mapped_column(String(20), default="")
    people_count: Mapped[int] = mapped_column(Integer, default=1)
    note: Mapped[str] = mapped_column(String(300), default="")
    distributed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    point: Mapped[CollectionPoint] = relationship()
    staff: Mapped[User | None] = relationship(foreign_keys=[distributed_by])
    items: Mapped[list["DistributionItem"]] = relationship(cascade="all, delete-orphan", order_by="DistributionItem.id")


class DistributionItem(Base):
    __tablename__ = "essential_distribution_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    distribution_id: Mapped[int] = mapped_column(ForeignKey("essential_distributions.id", ondelete="CASCADE"))
    item_type_id: Mapped[int] = mapped_column(ForeignKey("essential_item_types.id"))
    condition: Mapped[str] = mapped_column(String(4))
    quantity: Mapped[int] = mapped_column(Integer)

    item_type: Mapped[ItemType] = relationship()
