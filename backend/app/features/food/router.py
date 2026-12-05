from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import distinct, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ...core.database import get_db
from ...core.deps import get_current_user, get_optional_user, require_admin
from ...core.ratelimit import RateLimit
from ...models import User
from ..shelters.models import Shelter
from ..shelters.service import nearest_shelters
from . import schemas, service
from .models import ACTIVE_PICKUP, FoodListing, PickupRequest, Restaurant

router = APIRouter(prefix="/food")


def own_restaurant(db: Session, user: User) -> Restaurant | None:
    return db.scalar(select(Restaurant).where(Restaurant.user_id == user.id))


def active_restaurant(db: Session, user: User) -> Restaurant:
    restaurant = own_restaurant(db, user)
    if restaurant is None:
        raise HTTPException(400, "Register your restaurant first")
    if restaurant.status != "active":
        raise HTTPException(403, "Your restaurant is suspended. Please contact an admin.")
    return restaurant


def active_pickups(db: Session, user: User, as_owner: bool = False):
    query = select(PickupRequest.id).where(PickupRequest.status.in_(ACTIVE_PICKUP))
    if as_owner:
        return query.join(PickupRequest.listing).join(FoodListing.restaurant).where(Restaurant.user_id == user.id)
    return query.where(PickupRequest.volunteer_id == user.id)


# ---------- Restaurants ----------
@router.get("/restaurants/me", response_model=schemas.RestaurantOut | None, tags=["Food rescue"])
def get_my_restaurant(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return own_restaurant(db, user)


@router.put("/restaurants/me", response_model=schemas.RestaurantOut, tags=["Food rescue"])
def save_my_restaurant(data: schemas.RestaurantIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Registers the member's restaurant, or updates it. An admin can mark it as verified later."""
    restaurant = own_restaurant(db, user) or Restaurant(user_id=user.id)
    for key, value in data.model_dump().items():
        setattr(restaurant, key, value)
    db.add(restaurant)
    db.commit()
    return restaurant


@router.delete("/restaurants/me", status_code=204, tags=["Food rescue"])
def delete_my_restaurant(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    restaurant = own_restaurant(db, user)
    if restaurant is None:
        raise HTTPException(404, "You have no restaurant registered")
    if db.scalar(active_pickups(db, user, as_owner=True).limit(1)):
        raise HTTPException(409, "Some pickups are still in progress. Finish or cancel them first.")
    db.delete(restaurant)
    db.commit()


@router.get("/restaurants", response_model=list[schemas.RestaurantAdminOut], tags=["Food rescue"])
def list_restaurants(verified: bool | None = None, status: str = "", search: str = "",
                     _: User = Depends(require_admin), db: Session = Depends(get_db)):
    query = select(Restaurant, User).join(User, Restaurant.user_id == User.id).order_by(Restaurant.id.desc()).limit(200)
    if verified is not None:
        query = query.where(Restaurant.verified.is_(verified))
    if status:
        query = query.where(Restaurant.status == status)
    if search:
        query = query.where(or_(Restaurant.name.icontains(search, autoescape=True), User.name.icontains(search, autoescape=True)))
    return [{**{f: getattr(r, f) for f in schemas.RestaurantOut.model_fields}, "owner_name": u.name, "owner_email": u.email}
            for r, u in db.execute(query)]


@router.patch("/restaurants/{restaurant_id}", response_model=schemas.RestaurantOut, tags=["Food rescue"])
def update_restaurant(restaurant_id: int, data: schemas.RestaurantAdminUpdate,
                      _: User = Depends(require_admin), db: Session = Depends(get_db)):
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(404, "Restaurant not found")
    for key, value in data.model_dump(exclude_none=True).items():
        setattr(restaurant, key, value)
    db.commit()
    return restaurant


# ---------- Listings ----------
def load_listings(query):
    return query.options(selectinload(FoodListing.restaurant))


def my_pickup_statuses(db: Session, user: User | None, listing_ids: list[int]) -> dict[int, str]:
    if user is None or not listing_ids:
        return {}
    rows = db.execute(select(PickupRequest.listing_id, PickupRequest.status).where(
        PickupRequest.volunteer_id == user.id, PickupRequest.status.in_(ACTIVE_PICKUP),
        PickupRequest.listing_id.in_(listing_ids)))
    return {listing_id: status for listing_id, status in rows}


@router.post("/listings", response_model=schemas.ListingOut, status_code=201, tags=["Leftover food"],
             dependencies=[Depends(RateLimit(10, 600))])
def report_leftover_food(data: schemas.ListingIn, background: BackgroundTasks,
                         user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A restaurant reports food. Volunteers are e-mailed in the background."""
    restaurant = active_restaurant(db, user)
    listing = FoodListing(restaurant_id=restaurant.id, portions_available=data.portions_total, **data.model_dump())
    db.add(listing)
    db.flush()
    service.queue_notifications(db, listing)
    db.commit()
    background.add_task(service.send_listing_emails, listing.id)
    return service.listing_out(listing, user, {})


@router.get("/listings", response_model=list[schemas.ListingOut], tags=["Leftover food"])
def list_listings(
    state: str = "available", district: str = "", food_type: str = "", search: str = "", mine: bool = False,
    lat: float | None = Query(default=None, ge=-90, le=90), lng: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0),
    user: User | None = Depends(get_optional_user), db: Session = Depends(get_db),
):
    """With lat and lng the distance is added and the nearest food comes first. Otherwise the food that
    expires soonest comes first."""
    now = service.utcnow()
    query = load_listings(select(FoodListing).join(FoodListing.restaurant)).limit(200)
    if mine:
        if user is None:
            raise HTTPException(401, "Please log in to see your listings")
        query = query.where(Restaurant.user_id == user.id)
    else:
        query = query.where(Restaurant.status == "active")
    live = (FoodListing.status == "open", FoodListing.expires_at > now)
    if state == "available":
        query = query.where(*live, FoodListing.portions_available > 0)
    elif state == "claimed":
        query = query.where(*live, FoodListing.portions_available == 0)
    elif state == "expired":
        query = query.where(FoodListing.status == "open", FoodListing.expires_at <= now)
    elif state == "cancelled":
        query = query.where(FoodListing.status == "cancelled")
    if district:
        query = query.where(Restaurant.district == district)
    if food_type:
        query = query.where(FoodListing.food_type == food_type)
    if search:
        query = query.where(or_(FoodListing.title.icontains(search, autoescape=True),
                                FoodListing.description.icontains(search, autoescape=True),
                                Restaurant.name.icontains(search, autoescape=True)))
    query = query.order_by(FoodListing.expires_at if state == "available" else FoodListing.id.desc())
    listings = db.scalars(query).all()
    mine_status = my_pickup_statuses(db, user, [x.id for x in listings])
    origin = (lat, lng) if lat is not None and lng is not None else None
    result = [service.listing_out(x, user, mine_status, origin) for x in listings]
    if origin:
        if radius_km:
            result = [x for x in result if x["distance_km"] <= radius_km]
        result.sort(key=lambda x: x["distance_km"])
    return result


@router.get("/listings/{listing_id}", response_model=schemas.ListingDetail, tags=["Leftover food"])
def get_listing(listing_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    listing = db.scalar(load_listings(select(FoodListing).where(FoodListing.id == listing_id)).options(
        selectinload(FoodListing.pickups).selectinload(PickupRequest.volunteer), selectinload(FoodListing.notifications)))
    owner = user is not None and listing is not None and listing.restaurant.user_id == user.id
    manager = owner or (user is not None and user.role == "admin")
    if listing is None or (listing.restaurant.status != "active" and not manager):
        raise HTTPException(404, "Food listing not found")
    mine = my_pickup_statuses(db, user, [listing.id])
    data = service.listing_out(listing, user, mine)
    active_count = db.scalar(select(func.count()).select_from(active_pickups(db, user).subquery())) if user else 0
    data["can_manage"] = manager
    data["can_request"] = bool(user and user.is_volunteer and not owner and data["state"] == "available"
                               and listing.id not in mine and active_count < service.MAX_ACTIVE_PICKUPS)
    if manager:
        data["notified_count"] = len(listing.notifications)
        data["pickups"] = [{"id": p.id, "volunteer_name": p.volunteer_name,
                            "volunteer_phone": p.volunteer.phone if p.volunteer else None, "portions": p.portions,
                            "status": p.status, "created_at": p.created_at} for p in listing.pickups]
    return data


@router.post("/listings/{listing_id}/cancel", response_model=schemas.ListingOut, tags=["Leftover food"])
def cancel_listing(listing_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    listing = db.scalar(load_listings(select(FoodListing).where(FoodListing.id == listing_id))
                        .options(selectinload(FoodListing.pickups)).with_for_update(of=FoodListing))
    if listing is None or not (listing.restaurant.user_id == user.id or user.role == "admin"):
        raise HTTPException(404, "Food listing not found")
    if listing.status == "cancelled":
        raise HTTPException(409, "This listing is already cancelled")
    if any(p.status in ("accepted", "picked_up") for p in listing.pickups):
        raise HTTPException(409, "A volunteer is already collecting this food. Cancel that pickup first.")
    for pickup in listing.pickups:
        if pickup.status == "requested":
            pickup.status, pickup.note = "declined", "The restaurant cancelled this listing"
    listing.status = "cancelled"
    db.commit()
    return service.listing_out(listing, user, {})


# ---------- Pickups ----------
def load_pickups(query):
    return query.options(selectinload(PickupRequest.listing).selectinload(FoodListing.restaurant),
                         selectinload(PickupRequest.volunteer), selectinload(PickupRequest.shelter))


@router.post("/listings/{listing_id}/pickups", response_model=schemas.PickupOut, status_code=201, tags=["Pickups"],
             dependencies=[Depends(RateLimit(20, 600))])
def request_pickup(listing_id: int, data: schemas.PickupIn, background: BackgroundTasks,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A volunteer reserves some portions. The restaurant must accept before anyone collects."""
    if not user.is_volunteer:
        raise HTTPException(403, "Only designated volunteers can request pickups")
    listing = db.scalar(load_listings(select(FoodListing).where(FoodListing.id == listing_id))
                        .with_for_update(of=FoodListing))  # locked, so two volunteers cannot take the same portions
    if listing is None or listing.restaurant.status != "active":
        raise HTTPException(404, "Food listing not found")
    if listing.restaurant.user_id == user.id:
        raise HTTPException(400, "You cannot collect food from your own restaurant")
    if service.listing_state(listing) != "available":
        raise HTTPException(400, "This food is no longer available")
    if data.portions > listing.portions_available:
        raise HTTPException(409, f"Only {listing.portions_available} portion(s) are left")
    if listing.id in my_pickup_statuses(db, user, [listing.id]):
        raise HTTPException(409, "You already have a pickup request for this food")
    if len(db.scalars(active_pickups(db, user)).all()) >= service.MAX_ACTIVE_PICKUPS:
        raise HTTPException(409, f"You already have {service.MAX_ACTIVE_PICKUPS} pickups in progress. Finish one first.")
    listing.portions_available -= data.portions
    pickup = PickupRequest(listing_id=listing.id, volunteer_id=user.id, volunteer_name=user.name, portions=data.portions)
    db.add(pickup)
    db.commit()
    background.add_task(service.send_pickup_emails, pickup.id, "requested")
    return service.pickup_out(db.scalar(load_pickups(select(PickupRequest).where(PickupRequest.id == pickup.id))), user)


@router.get("/pickups", response_model=list[schemas.PickupOut], tags=["Pickups"])
def list_pickups(status: str = "active", view: str = "mine", user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """Pickups you collect as a volunteer, or that are for your restaurant. Admins can use view=all."""
    query = load_pickups(select(PickupRequest).join(PickupRequest.listing).join(FoodListing.restaurant)).limit(200)
    if not (view == "all" and user.role == "admin"):
        query = query.where(or_(PickupRequest.volunteer_id == user.id, Restaurant.user_id == user.id))
    if status == "active":
        query = query.where(PickupRequest.status.in_(ACTIVE_PICKUP))
    elif status != "all":
        query = query.where(PickupRequest.status == status)
    return [service.pickup_out(p, user) for p in db.scalars(query.order_by(PickupRequest.id.desc()))]


@router.patch("/pickups/{pickup_id}", response_model=schemas.PickupOut, tags=["Pickups"])
def update_pickup(pickup_id: int, data: schemas.PickupUpdate, background: BackgroundTasks,
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Moves a pickup forward: accepted or declined by the restaurant, then picked up and delivered by the volunteer."""
    pickup = db.scalar(load_pickups(select(PickupRequest).where(PickupRequest.id == pickup_id))
                       .with_for_update(of=PickupRequest))
    involved = pickup is not None and (pickup.volunteer_id == user.id or user.role == "admin"
                                       or pickup.listing.restaurant.user_id == user.id)
    if not involved:
        raise HTTPException(404, "Pickup not found")
    if data.status not in service.pickup_actions(pickup, user):
        raise HTTPException(409, f"This pickup is {pickup.status}, so you cannot mark it as {data.status} now")
    listing = db.scalar(select(FoodListing).where(FoodListing.id == pickup.listing_id).with_for_update())
    now = service.utcnow()
    if data.status == "accepted":
        if service.listing_state(listing, now) in ("expired", "cancelled"):
            raise HTTPException(409, "This food has expired or the listing was cancelled")
        pickup.accepted_at = now
    elif data.status in ("declined", "cancelled"):
        listing.portions_available = min(listing.portions_available + pickup.portions, listing.portions_total)
        pickup.note = data.note or pickup.note
    elif data.status == "picked_up":
        if listing.expires_at <= now:
            raise HTTPException(409, "This food has passed its best-before time. Do not collect it.")
        pickup.picked_up_at = now
    elif data.status == "delivered":
        if data.shelter_id and db.get(Shelter, data.shelter_id) is None:
            raise HTTPException(404, "Shelter not found")
        pickup.delivered_at = now
        pickup.delivered_to, pickup.people_served = data.delivered_to, data.people_served
        pickup.shelter_id, pickup.delivery_lat, pickup.delivery_lng = data.shelter_id, data.delivery_lat, data.delivery_lng
        pickup.note = data.note or pickup.note
    elif data.status == "failed":
        pickup.note = data.note
    pickup.status = data.status
    db.commit()
    if data.status in ("accepted", "declined", "delivered"):
        background.add_task(service.send_pickup_emails, pickup.id, data.status)
    return service.pickup_out(db.scalar(load_pickups(select(PickupRequest).where(PickupRequest.id == pickup_id))), user)


# ---------- Public numbers and helpers ----------
@router.get("/impact", tags=["Food rescue"])
def impact(db: Session = Depends(get_db)):
    now = service.utcnow()
    delivered = PickupRequest.status == "delivered"
    portions, people, deliveries, volunteers = db.execute(select(
        func.coalesce(func.sum(PickupRequest.portions), 0), func.coalesce(func.sum(PickupRequest.people_served), 0),
        func.count(PickupRequest.id), func.count(distinct(PickupRequest.volunteer_id))).where(delivered)).one()
    live = db.execute(select(func.count(FoodListing.id), func.coalesce(func.sum(FoodListing.portions_available), 0))
                      .join(FoodListing.restaurant).where(FoodListing.status == "open", FoodListing.expires_at > now,
                                                          FoodListing.portions_available > 0, Restaurant.status == "active")).one()
    restaurants = db.scalar(select(func.count(Restaurant.id)).where(Restaurant.status == "active"))
    return {"portions_delivered": int(portions), "people_served": int(people), "deliveries": deliveries,
            "volunteers": volunteers, "listings_available": live[0], "portions_available": int(live[1]),
            "restaurants": restaurants}


@router.get("/nearby-shelters", tags=["Pickups"])
def shelters_for_delivery(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180),
                          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The nearest open shelters (module 1), offered as places to deliver the food."""
    if not (user.is_volunteer or user.role == "admin"):
        raise HTTPException(403, "Only volunteers can do this")
    return nearest_shelters(db, lat, lng, limit=5)
