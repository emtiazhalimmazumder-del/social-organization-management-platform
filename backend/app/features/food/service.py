"""Food listing states, what each person may do with a pickup, and e-mail."""
from datetime import datetime, timezone

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.database import SessionLocal
from ...core.email import email_layout, send_email
from ...core.geo import distance_km
from ...models import User
from .models import FoodListing, FoodNotification, PickupRequest, Restaurant

MAX_VOLUNTEERS_EMAILED = 20  # protects the free e-mail quota
MAX_ACTIVE_PICKUPS = 3  # one volunteer cannot hold more than this at once


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def listing_state(listing: FoodListing, at: datetime | None = None) -> str:
    at = at or utcnow()
    if listing.status == "cancelled":
        return "cancelled"
    if listing.expires_at <= at:
        return "expired"
    return "claimed" if listing.portions_available <= 0 else "available"


def restaurant_brief(restaurant: Restaurant, show_phone: bool) -> dict:
    return {"id": restaurant.id, "name": restaurant.name, "address": restaurant.address,
            "district": restaurant.district, "latitude": restaurant.latitude, "longitude": restaurant.longitude,
            "phone": restaurant.phone if show_phone else None, "verified": restaurant.verified}


def listing_out(listing: FoodListing, user: User | None, my_pickups: dict[int, str],
                origin: tuple[float, float] | None = None) -> dict:
    at = utcnow()
    state = listing_state(listing, at)
    fields = ("id", "title", "description", "food_type", "portions_total", "portions_available", "ready_at",
              "expires_at", "pickup_note", "created_at")
    data = {f: getattr(listing, f) for f in fields}
    data["state"] = state
    data["minutes_left"] = max(int((listing.expires_at - at).total_seconds() // 60), 0) if state in ("available", "claimed") else None
    data["restaurant"] = restaurant_brief(listing.restaurant, user is not None)
    data["my_pickup"] = my_pickups.get(listing.id)
    if origin:
        data["distance_km"] = round(distance_km(*origin, listing.restaurant.latitude, listing.restaurant.longitude), 2)
    return data


def pickup_actions(pickup: PickupRequest, user: User) -> list[str]:
    owner = pickup.listing.restaurant.user_id == user.id
    admin = user.role == "admin"
    volunteer = pickup.volunteer_id == user.id
    actions = []
    if pickup.status == "requested":
        if owner or admin:
            actions += ["accepted", "declined"]
        if volunteer:
            actions.append("cancelled")
    elif pickup.status == "accepted":
        if volunteer:
            actions.append("picked_up")
        if volunteer or owner or admin:
            actions.append("cancelled")
    elif pickup.status == "picked_up" and volunteer:
        actions += ["delivered", "failed"]
    return actions


def pickup_out(pickup: PickupRequest, user: User) -> dict:
    listing, restaurant = pickup.listing, pickup.listing.restaurant
    fields = ("id", "listing_id", "portions", "status", "note", "created_at", "accepted_at", "picked_up_at",
              "delivered_at", "delivered_to", "people_served")
    data = {f: getattr(pickup, f) for f in fields}
    data.update({
        "listing_title": listing.title, "expires_at": listing.expires_at,
        "restaurant_name": restaurant.name, "restaurant_address": restaurant.address,
        "restaurant_phone": restaurant.phone, "restaurant_latitude": restaurant.latitude,
        "restaurant_longitude": restaurant.longitude,
        "volunteer_name": pickup.volunteer_name,
        "volunteer_phone": pickup.volunteer.phone if pickup.volunteer else None,
        "shelter_name": pickup.shelter.name if pickup.shelter else None,
        "as_volunteer": pickup.volunteer_id == user.id,
        "as_owner": restaurant.user_id == user.id,
        "actions": pickup_actions(pickup, user),
    })
    return data


# ---------- e-mail ----------
def queue_notifications(db: Session, listing: FoodListing) -> int:
    """Records a pending e-mail for volunteers, those in the restaurant's district first."""
    done = {n.volunteer_id for n in listing.notifications}
    same_district_first = case((User.district == listing.restaurant.district, 0), else_=1)
    volunteers = db.scalars(select(User).where(User.is_volunteer, User.id != listing.restaurant.user_id)
                            .order_by(same_district_first, User.id))
    new = [v for v in volunteers if v.id not in done][:MAX_VOLUNTEERS_EMAILED]
    for volunteer in new:
        listing.notifications.append(FoodNotification(volunteer_id=volunteer.id))
    return len(new)


def page_link(listing_id: int | None = None) -> str:
    return f"{settings.app_url}/features/food/" + (f"?listing={listing_id}" if listing_id else "")


def send_listing_emails(listing_id: int) -> None:
    """Runs after the response is sent: tells volunteers about the new food."""
    with SessionLocal() as db:
        listing = db.get(FoodListing, listing_id)
        if listing is None:
            return
        restaurant = listing.restaurant
        for note in listing.notifications:
            if note.status != "queued":
                continue
            html = email_layout(
                "Leftover food is available",
                f"{note.volunteer.name}, a restaurant has food that needs a volunteer.",
                [("Food", listing.title), ("Portions", str(listing.portions_total)),
                 ("Restaurant", f"{restaurant.name}, {restaurant.address}"),
                 ("Best before", listing.expires_at.astimezone(timezone.utc).strftime("%d %b %Y %H:%M UTC")),
                 ("Pickup note", listing.pickup_note)],
                ("Request a pickup", page_link(listing.id)),
            )
            result = send_email(note.volunteer.email, f"Food available: {listing.title} ({restaurant.district})", html)
            note.status, note.detail = result.status, result.detail
            db.commit()


def send_pickup_emails(pickup_id: int, event: str) -> None:
    """event: requested (to the restaurant), accepted or declined (to the volunteer), delivered (to the restaurant)."""
    with SessionLocal() as db:
        pickup = db.get(PickupRequest, pickup_id)
        if pickup is None:
            return
        listing = pickup.listing
        owner, volunteer = listing.restaurant.owner, pickup.volunteer
        if event in ("requested", "delivered"):
            to = owner
        else:
            to = volunteer
        if to is None:
            return
        subjects = {
            "requested": ("A volunteer wants to collect your food", f"{pickup.volunteer_name} requested {pickup.portions} portion(s)."),
            "accepted": ("Your pickup was accepted", "The restaurant accepted your request. Please collect the food in time."),
            "declined": ("Your pickup was declined", "The restaurant could not accept your request."),
            "delivered": ("Your food reached people in need", f"{pickup.people_served} people were served. Thank you!"),
        }
        title, intro = subjects[event]
        rows = [("Food", listing.title), ("Portions", str(pickup.portions)), ("Restaurant", listing.restaurant.name)]
        if event == "delivered":
            rows.append(("Delivered to", pickup.delivered_to or ""))
        if pickup.note and event == "declined":
            rows.append(("Reason", pickup.note))
        send_email(to.email, title, email_layout(title, f"{to.name}, {intro}", rows, ("Open Food Rescue", page_link(listing.id))))
