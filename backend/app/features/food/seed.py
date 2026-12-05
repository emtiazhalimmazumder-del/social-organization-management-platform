"""Sample restaurants, food and one finished delivery, for demonstrations."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from .models import FoodListing, PickupRequest, Restaurant
from .service import utcnow


def seed(db: Session) -> None:
    if db.scalar(select(Restaurant.id).limit(1)):
        return

    def user(email):
        return db.scalar(select(User).where(User.email == email))

    nusrat, tanvir, rahim, karima = (user(e) for e in ("nusrat@example.com", "tanvir@example.com",
                                                      "rahim@example.com", "karima@example.com"))
    if not (nusrat and tanvir):
        return
    kitchen = Restaurant(user_id=nusrat.id, name="Nusrat's Kitchen (sample)", address="House 12, Road 5, Dhanmondi",
                         district="Dhaka", latitude=23.7461, longitude=90.3742, phone=nusrat.phone, verified=True)
    biryani = Restaurant(user_id=tanvir.id, name="Sylhet Biryani House (sample)", address="Zindabazar", district="Sylhet",
                         latitude=24.8949, longitude=91.8687, phone=tanvir.phone, verified=True)
    db.add_all([kitchen, biryani])
    db.flush()
    now = utcnow()
    chicken = FoodListing(restaurant_id=kitchen.id, title="Chicken biryani and salad", food_type="cooked_meal",
                          description="Cooked this evening, packed in boxes.", portions_total=30, portions_available=30,
                          ready_at=now, expires_at=now + timedelta(hours=24), pickup_note="Ask for the manager at the back door")
    bread = FoodListing(restaurant_id=kitchen.id, title="Bread, buns and cakes", food_type="bakery", portions_total=20,
                        portions_available=20, ready_at=now, expires_at=now + timedelta(hours=48))
    curry = FoodListing(restaurant_id=biryani.id, title="Beef curry and rice", food_type="cooked_meal", portions_total=15,
                        portions_available=15, ready_at=now, expires_at=now + timedelta(hours=18))
    old = FoodListing(restaurant_id=kitchen.id, title="Vegetable khichuri (sample, finished)", food_type="cooked_meal",
                      portions_total=40, portions_available=15, ready_at=now - timedelta(days=2),
                      expires_at=now - timedelta(days=1))
    db.add_all([chicken, bread, curry, old])
    db.flush()
    if rahim:  # a finished delivery, so the impact numbers are not empty
        db.add(PickupRequest(
            listing_id=old.id, volunteer_id=rahim.id, volunteer_name=rahim.name, portions=25, status="delivered",
            accepted_at=now - timedelta(days=2), picked_up_at=now - timedelta(days=2), delivered_at=now - timedelta(days=2),
            delivered_to="Kamalapur railway station area (sample)", people_served=30))
    if karima:  # a request that is waiting for the restaurant
        chicken.portions_available -= 10
        db.add(PickupRequest(listing_id=chicken.id, volunteer_id=karima.id, volunteer_name=karima.name, portions=10))
