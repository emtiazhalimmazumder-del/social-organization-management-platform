from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ...core.database import get_db
from ...core.deps import get_current_user, require_admin
from ...core.ratelimit import RateLimit
from ...models import User
from ..campaigns.models import Campaign
from ..campaigns.service import is_open as campaign_is_open
from . import schemas, service
from .models import (CollectionPoint, Distribution, DistributionItem, DonationOffer, ItemType, NeedItem, NeedRequest,
                     OfferItem, Stock, StockMovement)

router = APIRouter(prefix="/essentials")


def staff_only(user: User = Depends(get_current_user)) -> User:
    if not service.is_staff(user):
        raise HTTPException(403, "Only volunteers and admins can do this")
    return user


def get_or_404(db: Session, model, ident: int, what: str):
    item = db.get(model, ident)
    if item is None:
        raise HTTPException(404, f"{what} not found")
    return item


def check_item_types(db: Session, ids: list[int]) -> None:
    found = {t.id for t in db.scalars(select(ItemType).where(ItemType.id.in_(ids), ItemType.is_active))}
    if found != set(ids):
        raise HTTPException(400, "One of the chosen items does not exist or is no longer accepted")


# ---------- Item types ----------
@router.get("/item-types", response_model=list[schemas.ItemTypeOut], tags=["Essentials"])
def list_item_types(include_inactive: bool = False, db: Session = Depends(get_db)):
    query = select(ItemType).order_by(ItemType.category, ItemType.name)
    if not include_inactive:
        query = query.where(ItemType.is_active)
    return db.scalars(query).all()


@router.post("/item-types", response_model=schemas.ItemTypeOut, status_code=201, tags=["Essentials"])
def create_item_type(data: schemas.ItemTypeIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    item = ItemType(**data.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This item already exists in that category") from None
    return item


@router.patch("/item-types/{type_id}", response_model=schemas.ItemTypeOut, tags=["Essentials"])
def update_item_type(type_id: int, data: schemas.ItemTypeUpdate, _: User = Depends(require_admin),
                     db: Session = Depends(get_db)):
    item = get_or_404(db, ItemType, type_id, "Item")
    for key, value in data.model_dump(exclude_none=True).items():
        setattr(item, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This item already exists in that category") from None
    return item


# ---------- Collection points ----------
@router.get("/points", response_model=list[schemas.PointOut], tags=["Collection points"])
def list_points(
    district: str = "", search: str = "", include_inactive: bool = False,
    lat: float | None = Query(default=None, ge=-90, le=90), lng: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0), db: Session = Depends(get_db),
):
    """With lat and lng the distance is added and the nearest points come first."""
    query = select(CollectionPoint).order_by(CollectionPoint.name)
    if not include_inactive:
        query = query.where(CollectionPoint.is_active)
    if district:
        query = query.where(CollectionPoint.district == district)
    if search:
        query = query.where(or_(CollectionPoint.name.icontains(search, autoescape=True),
                                CollectionPoint.address.icontains(search, autoescape=True)))
    totals = service.stock_totals(db)
    origin = (lat, lng) if lat is not None and lng is not None else None
    result = [service.point_out(p, totals, origin) for p in db.scalars(query)]
    if origin:
        if radius_km:
            result = [p for p in result if p["distance_km"] <= radius_km]
        result.sort(key=lambda p: p["distance_km"])
    return result


@router.get("/points/{point_id}", response_model=schemas.PointOut, tags=["Collection points"])
def get_point(point_id: int, db: Session = Depends(get_db)):
    return service.point_out(get_or_404(db, CollectionPoint, point_id, "Collection point"), service.stock_totals(db))


@router.post("/points", response_model=schemas.PointOut, status_code=201, tags=["Collection points"])
def create_point(data: schemas.PointIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    point = CollectionPoint(**data.model_dump())
    db.add(point)
    db.commit()
    return service.point_out(point, {})


@router.put("/points/{point_id}", response_model=schemas.PointOut, tags=["Collection points"])
def update_point(point_id: int, data: schemas.PointIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    point = get_or_404(db, CollectionPoint, point_id, "Collection point")
    for key, value in data.model_dump().items():
        setattr(point, key, value)
    db.commit()
    return service.point_out(point, service.stock_totals(db))


@router.delete("/points/{point_id}", status_code=204, tags=["Collection points"])
def delete_point(point_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    point = get_or_404(db, CollectionPoint, point_id, "Collection point")
    used = any(db.scalar(select(m.id).where(m.point_id == point.id).limit(1))
               for m in (Stock, StockMovement, DonationOffer, Distribution))
    if used:
        raise HTTPException(409, "This collection point has records, so it cannot be deleted. Deactivate it instead.")
    db.delete(point)
    db.commit()


# ---------- Donation offers ----------
def load_offers(query):
    return query.options(selectinload(DonationOffer.items).selectinload(OfferItem.item_type),
                         selectinload(DonationOffer.point), selectinload(DonationOffer.campaign))


@router.post("/offers", response_model=schemas.OfferOut, status_code=201, tags=["Donating items"],
             dependencies=[Depends(RateLimit(10, 600))])
def pledge_items(data: schemas.OfferIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The donor promises items for a collection point. Stock changes only when staff receive them."""
    point = get_or_404(db, CollectionPoint, data.point_id, "Collection point")
    if not point.is_active:
        raise HTTPException(400, "This collection point is not accepting donations now")
    check_item_types(db, [i.item_type_id for i in data.items])
    if data.campaign_id:
        campaign = db.get(Campaign, data.campaign_id)
        if campaign is None or not campaign_is_open(campaign):
            raise HTTPException(400, "That campaign is not open")
    offer = DonationOffer(donor_id=user.id, donor_name=user.name, point_id=point.id,
                          campaign_id=data.campaign_id, note=data.note)
    offer.items = [OfferItem(**i.model_dump()) for i in data.items]
    db.add(offer)
    db.commit()
    return service.offer_out(db.scalar(load_offers(select(DonationOffer).where(DonationOffer.id == offer.id))), user)


@router.get("/offers", response_model=list[schemas.OfferOut], tags=["Donating items"])
def list_offers(status: str = "", point_id: int | None = None, mine: bool = False,
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Staff see every offer; other members see their own."""
    query = load_offers(select(DonationOffer)).order_by(DonationOffer.id.desc()).limit(200)
    if mine or not service.is_staff(user):
        query = query.where(DonationOffer.donor_id == user.id)
    if status:
        query = query.where(DonationOffer.status == status)
    if point_id:
        query = query.where(DonationOffer.point_id == point_id)
    return [service.offer_out(o, user) for o in db.scalars(query)]


def find_offer(db: Session, offer_id: int, lock: bool = False) -> DonationOffer:
    query = load_offers(select(DonationOffer).where(DonationOffer.id == offer_id))
    if lock:
        query = query.with_for_update(of=DonationOffer)
    offer = db.scalar(query)
    if offer is None:
        raise HTTPException(404, "Donation not found")
    return offer


@router.post("/offers/{offer_id}/receive", response_model=schemas.OfferOut, tags=["Donating items"])
def receive_offer(offer_id: int, data: schemas.ReceiveIn, user: User = Depends(staff_only),
                  db: Session = Depends(get_db)):
    """Staff counted what arrived at the collection point. The stock goes up by those numbers."""
    offer = find_offer(db, offer_id, lock=True)
    if offer.status != "pledged":
        raise HTTPException(409, f"This donation was already {offer.status}")
    lines = {line.id: line for line in offer.items}
    if {i.line_id for i in data.items} != set(lines):
        raise HTTPException(422, "Give the received quantity for every item of this donation")
    if not any(i.received_quantity for i in data.items):
        raise HTTPException(400, "Nothing was received. Cancel the donation instead.")
    for entry in sorted(data.items, key=lambda i: i.line_id):
        line = lines[entry.line_id]
        line.received_quantity = entry.received_quantity
        if entry.received_quantity:
            service.change_stock(db, offer.point_id, line.item_type_id, line.condition, entry.received_quantity,
                                 reason="donation", note=f"Donation #{offer.id} from {offer.donor_name}",
                                 reference_id=offer.id, user_id=user.id)
    offer.status = "received"
    offer.received_at = datetime.now(timezone.utc)
    offer.received_by = user.id
    db.commit()
    return service.offer_out(find_offer(db, offer_id), user)


@router.post("/offers/{offer_id}/cancel", response_model=schemas.OfferOut, tags=["Donating items"])
def cancel_offer(offer_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    offer = find_offer(db, offer_id, lock=True)
    if not (offer.donor_id == user.id or service.is_staff(user)):
        raise HTTPException(404, "Donation not found")
    if offer.status != "pledged":
        raise HTTPException(409, f"This donation was already {offer.status}")
    offer.status = "cancelled"
    db.commit()
    return service.offer_out(find_offer(db, offer_id), user)


# ---------- Stock (staff) ----------
def stock_row(row: Stock) -> dict:
    return {"id": row.id, "point_id": row.point_id, "point_name": row.point.name, "item_type_id": row.item_type_id,
            "item_name": row.item_type.name, "category": row.item_type.category, "condition": row.condition,
            "quantity": row.quantity, "low": row.quantity < service.LOW_STOCK}


@router.get("/stock", response_model=list[schemas.StockOut], tags=["Inventory"])
def list_stock(point_id: int | None = None, category: str = "", low_only: bool = False,
               _: User = Depends(staff_only), db: Session = Depends(get_db)):
    query = (select(Stock).join(Stock.item_type).options(selectinload(Stock.point), selectinload(Stock.item_type))
             .order_by(Stock.point_id, ItemType.category, ItemType.name, Stock.condition))
    if point_id:
        query = query.where(Stock.point_id == point_id)
    if category:
        query = query.where(ItemType.category == category)
    if low_only:
        query = query.where(Stock.quantity < service.LOW_STOCK)
    return [stock_row(r) for r in db.scalars(query)]


@router.get("/movements", response_model=list[schemas.MovementOut], tags=["Inventory"])
def list_movements(point_id: int | None = None, item_type_id: int | None = None, limit: int = Query(100, ge=1, le=500),
                   _: User = Depends(staff_only), db: Session = Depends(get_db)):
    query = (select(StockMovement, User.name).outerjoin(User, StockMovement.created_by == User.id)
             .options(selectinload(StockMovement.point), selectinload(StockMovement.item_type))
             .order_by(StockMovement.id.desc()).limit(limit))
    if point_id:
        query = query.where(StockMovement.point_id == point_id)
    if item_type_id:
        query = query.where(StockMovement.item_type_id == item_type_id)
    return [{"id": m.id, "point_name": m.point.name, "item_name": m.item_type.name, "condition": m.condition,
             "change": m.change, "reason": m.reason, "note": m.note, "by": name, "created_at": m.created_at}
            for m, name in db.execute(query)]


@router.post("/stock/adjust", response_model=schemas.StockOut, tags=["Inventory"])
def adjust_stock(data: schemas.AdjustIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Corrects the stock, for example after damaged items are thrown away. A reason is required."""
    get_or_404(db, CollectionPoint, data.point_id, "Collection point")
    check_item_types(db, [data.item_type_id])
    try:
        row = service.change_stock(db, data.point_id, data.item_type_id, data.condition, data.change,
                                   reason="adjustment", note=data.note, user_id=admin.id)
    except service.NotEnoughStock as error:
        raise HTTPException(409, f"Only {error.available} in stock, so the stock cannot go down by {-data.change}") from None
    db.commit()
    return stock_row(db.scalar(select(Stock).where(Stock.id == row.id)
                               .options(selectinload(Stock.point), selectinload(Stock.item_type))))


# ---------- Needs ----------
def load_needs(query):
    return query.options(selectinload(NeedRequest.items).selectinload(NeedItem.item_type))


@router.post("/needs", response_model=schemas.NeedOut, status_code=201, tags=["Asking for help"],
             dependencies=[Depends(RateLimit(10, 600))])
def ask_for_essentials(data: schemas.NeedIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_item_types(db, [i.item_type_id for i in data.items])
    need = NeedRequest(user_id=user.id, **data.model_dump(exclude={"items"}))
    need.items = [NeedItem(**i.model_dump()) for i in data.items]
    db.add(need)
    db.commit()
    return service.need_out(db.scalar(load_needs(select(NeedRequest).where(NeedRequest.id == need.id))), user)


@router.get("/needs", response_model=list[schemas.NeedOut], tags=["Asking for help"])
def list_needs(status: str = "", mine: bool = False, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    query = load_needs(select(NeedRequest)).order_by(NeedRequest.id.desc()).limit(200)
    if mine or not service.is_staff(user):
        query = query.where(NeedRequest.user_id == user.id)
    if status:
        query = query.where(NeedRequest.status == status)
    return [service.need_out(n, user) for n in db.scalars(query)]


def find_need(db: Session, need_id: int) -> NeedRequest:
    need = db.scalar(load_needs(select(NeedRequest).where(NeedRequest.id == need_id)).with_for_update(of=NeedRequest))
    if need is None:
        raise HTTPException(404, "Request not found")
    return need


@router.post("/needs/{need_id}/cancel", response_model=schemas.NeedOut, tags=["Asking for help"])
def cancel_need(need_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    need = find_need(db, need_id)
    if need.user_id != user.id:
        raise HTTPException(404, "Request not found")
    if need.status != "pending":
        raise HTTPException(409, f"This request is already {need.status}")
    need.status, need.closed_at = "cancelled", datetime.now(timezone.utc)
    db.commit()
    return service.need_out(need, user)


@router.post("/needs/{need_id}/reject", response_model=schemas.NeedOut, tags=["Asking for help"])
def reject_need(need_id: int, data: schemas.RejectIn, user: User = Depends(staff_only), db: Session = Depends(get_db)):
    need = find_need(db, need_id)
    if need.status != "pending":
        raise HTTPException(409, f"This request is already {need.status}")
    need.status, need.response_note, need.closed_at = "rejected", data.note, datetime.now(timezone.utc)
    db.commit()
    return service.need_out(need, user)


# ---------- Distribution (staff) ----------
@router.post("/distributions", response_model=schemas.DistributionOut, status_code=201, tags=["Distribution"])
def distribute(data: schemas.DistributionIn, user: User = Depends(staff_only), db: Session = Depends(get_db)):
    """Hands out items from a collection point. The stock goes down, and a linked request is marked fulfilled."""
    point = get_or_404(db, CollectionPoint, data.point_id, "Collection point")
    check_item_types(db, [i.item_type_id for i in data.items])
    need = None
    if data.need_id:
        need = find_need(db, data.need_id)
        if need.status != "pending":
            raise HTTPException(409, f"That request is already {need.status}")
    names = {t.id: t.name for t in db.scalars(select(ItemType).where(ItemType.id.in_([i.item_type_id for i in data.items])))}
    item = Distribution(point_id=point.id, need_id=data.need_id, distributed_by=user.id,
                        **data.model_dump(exclude={"items", "point_id", "need_id"}))
    item.items = [DistributionItem(**i.model_dump()) for i in data.items]
    db.add(item)
    db.flush()
    for line in sorted(data.items, key=lambda i: (i.item_type_id, i.condition)):  # fixed order avoids deadlocks
        try:
            service.change_stock(db, point.id, line.item_type_id, line.condition, -line.quantity,
                                 reason="distribution", note=f"Given to {data.beneficiary_name}",
                                 reference_id=item.id, user_id=user.id)
        except service.NotEnoughStock as error:
            db.rollback()
            raise HTTPException(409, f"Not enough {names[line.item_type_id]} ({line.condition}) at {point.name}: "
                                     f"{error.available} in stock") from None
    if need:
        need.status, need.closed_at = "fulfilled", datetime.now(timezone.utc)
    db.commit()
    created = db.scalar(select(Distribution).where(Distribution.id == item.id).options(
        selectinload(Distribution.items).selectinload(DistributionItem.item_type), selectinload(Distribution.point),
        selectinload(Distribution.staff)))
    return service.distribution_out(created)


@router.get("/distributions", response_model=list[schemas.DistributionOut], tags=["Distribution"])
def list_distributions(point_id: int | None = None, _: User = Depends(staff_only), db: Session = Depends(get_db)):
    query = select(Distribution).options(
        selectinload(Distribution.items).selectinload(DistributionItem.item_type), selectinload(Distribution.point),
        selectinload(Distribution.staff)).order_by(Distribution.id.desc()).limit(200)
    if point_id:
        query = query.where(Distribution.point_id == point_id)
    return [service.distribution_out(d) for d in db.scalars(query)]


# ---------- Public numbers ----------
@router.get("/impact", tags=["Essentials"])
def impact(db: Session = Depends(get_db)):
    received = db.scalar(select(func.coalesce(func.sum(StockMovement.change), 0)).where(StockMovement.reason == "donation"))
    given = db.scalar(select(func.coalesce(-func.sum(StockMovement.change), 0)).where(StockMovement.reason == "distribution"))
    in_stock = db.scalar(select(func.coalesce(func.sum(Stock.quantity), 0)))
    families, people = db.execute(select(func.count(Distribution.id), func.coalesce(func.sum(Distribution.people_count), 0))).one()
    points = db.scalar(select(func.count(CollectionPoint.id)).where(CollectionPoint.is_active))
    return {"items_received": int(received), "items_distributed": int(given), "in_stock": int(in_stock),
            "families_helped": families, "people_helped": int(people), "collection_points": points}
