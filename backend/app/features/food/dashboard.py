"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import ACTIVE_PICKUP, FoodListing, PickupRequest, Restaurant
from .service import utcnow


def stats(db: Session, user) -> list[dict]:
    now = utcnow()
    portions = db.scalar(
        select(func.coalesce(func.sum(FoodListing.portions_available), 0)).join(FoodListing.restaurant)
        .where(FoodListing.status == "open", FoodListing.expires_at > now, Restaurant.status == "active"))
    delivered = db.scalar(select(func.coalesce(func.sum(PickupRequest.portions), 0)).where(PickupRequest.status == "delivered"))
    result = [{"label": "Food portions available", "value": portions}, {"label": "Portions delivered", "value": delivered}]
    if user.is_volunteer:
        result.append({"label": "My active pickups", "value": db.scalar(
            select(func.count(PickupRequest.id)).where(PickupRequest.volunteer_id == user.id,
                                                       PickupRequest.status.in_(ACTIVE_PICKUP)))})
    restaurant = db.scalar(select(Restaurant).where(Restaurant.user_id == user.id))
    if restaurant:
        result.append({"label": "Pickup requests waiting", "value": db.scalar(
            select(func.count(PickupRequest.id)).join(PickupRequest.listing)
            .where(FoodListing.restaurant_id == restaurant.id, PickupRequest.status == "requested"))})
    return result


def activity(db: Session, user) -> list[dict]:
    now = utcnow()
    listings = db.scalars(select(FoodListing).join(FoodListing.restaurant)
                          .where(FoodListing.status == "open", FoodListing.expires_at > now, Restaurant.status == "active")
                          .order_by(FoodListing.id.desc()).limit(3))
    items = [{"text": f"Food available: {x.title} at {x.restaurant.name} ({x.portions_available} portions)",
              "time": x.created_at, "link": f"/features/food/?listing={x.id}"} for x in listings]
    mine = db.scalars(select(PickupRequest).where(PickupRequest.volunteer_id == user.id)
                      .order_by(PickupRequest.id.desc()).limit(3))
    items += [{"text": f"Your pickup of {p.listing.title} is {label_status(p.status)}",
               "time": p.delivered_at or p.picked_up_at or p.accepted_at or p.created_at,
               "link": "/features/food/#pickups"} for p in mine]
    return items


def label_status(status: str) -> str:
    return status.replace("_", " ")
