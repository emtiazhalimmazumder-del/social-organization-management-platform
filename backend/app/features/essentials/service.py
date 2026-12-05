"""Stock handling and the shapes returned by the essentials APIs."""
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ...core.geo import distance_km
from ...models import User
from .models import (CollectionPoint, Distribution, DonationOffer, NeedRequest, Stock, StockMovement)

LOW_STOCK = 10  # fewer pieces than this is shown as "low"


class NotEnoughStock(Exception):
    def __init__(self, available: int):
        super().__init__(f"{available} in stock")
        self.available = available


def is_staff(user: User) -> bool:
    return user.role == "admin" or user.is_volunteer


def change_stock(db: Session, point_id: int, item_type_id: int, condition: str, delta: int, *,
                 reason: str, note: str = "", reference_id: int | None = None, user_id: int | None = None) -> Stock:
    """Adds (delta > 0) or removes (delta < 0) pieces. The stock row is locked, so two people
    handing out the last blanket at the same moment cannot both succeed."""
    key = {"point_id": point_id, "item_type_id": item_type_id, "condition": condition}
    if delta > 0:  # make sure the row exists before locking it
        db.execute(insert(Stock).values(**key, quantity=0)
                   .on_conflict_do_nothing(index_elements=["point_id", "item_type_id", "condition"]))
    row = db.scalar(select(Stock).where(*(getattr(Stock, k) == v for k, v in key.items())).with_for_update())
    available = row.quantity if row else 0
    if available + delta < 0:
        raise NotEnoughStock(available)
    row.quantity += delta
    db.add(StockMovement(**key, change=delta, reason=reason, note=note, reference_id=reference_id, created_by=user_id))
    return row


def stock_totals(db: Session) -> dict[int, int]:
    return {point_id: int(total) for point_id, total in
            db.execute(select(Stock.point_id, func.sum(Stock.quantity)).group_by(Stock.point_id))}


def point_out(point: CollectionPoint, totals: dict[int, int], origin: tuple[float, float] | None = None) -> dict:
    fields = ("id", "name", "address", "district", "latitude", "longitude", "phone", "open_hours", "is_active")
    data = {f: getattr(point, f) for f in fields}
    data["items_in_stock"] = totals.get(point.id, 0)
    if origin:
        data["distance_km"] = round(distance_km(*origin, point.latitude, point.longitude), 2)
    return data


def offer_out(offer: DonationOffer, user: User) -> dict:
    return {
        "id": offer.id, "donor_name": offer.donor_name, "point_id": offer.point_id, "point_name": offer.point.name,
        "campaign_id": offer.campaign_id, "campaign_title": offer.campaign.title if offer.campaign else None,
        "note": offer.note, "status": offer.status, "created_at": offer.created_at, "received_at": offer.received_at,
        "mine": offer.donor_id == user.id,
        "items": [{"id": i.id, "item_type_id": i.item_type_id, "item_name": i.item_type.name,
                   "category": i.item_type.category, "condition": i.condition, "quantity": i.quantity,
                   "received_quantity": i.received_quantity} for i in offer.items],
    }


def need_out(need: NeedRequest, user: User) -> dict:
    fields = ("id", "name", "phone", "district", "address", "people_count", "note", "status", "response_note",
              "created_at", "closed_at")
    return {
        **{f: getattr(need, f) for f in fields},
        "mine": need.user_id == user.id,
        "items": [{"item_type_id": i.item_type_id, "item_name": i.item_type.name, "category": i.item_type.category,
                   "quantity": i.quantity} for i in need.items],
    }


def distribution_out(item: Distribution) -> dict:
    return {
        "id": item.id, "point_id": item.point_id, "point_name": item.point.name, "need_id": item.need_id,
        "beneficiary_name": item.beneficiary_name, "beneficiary_phone": item.beneficiary_phone,
        "people_count": item.people_count, "note": item.note, "by": item.staff.name if item.staff else None,
        "created_at": item.created_at,
        "items": [{"item_name": i.item_type.name, "category": i.item_type.category, "condition": i.condition,
                   "quantity": i.quantity} for i in item.items],
    }
