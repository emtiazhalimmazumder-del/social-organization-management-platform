"""Sample item types, collection points, stock and requests, for demonstrations."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from ..campaigns.models import Campaign
from .models import (CollectionPoint, DonationOffer, Distribution, DistributionItem, ItemType, NeedItem, NeedRequest,
                     OfferItem)
from .service import change_stock

ITEM_TYPES = [
    ("clothes", "Men's clothes"), ("clothes", "Women's clothes"), ("clothes", "Children's clothes"),
    ("clothes", "Winter jackets and sweaters"), ("blankets", "Blankets"), ("blankets", "Quilts"),
    ("shoes", "Shoes and sandals"), ("hygiene", "Soap and hygiene kits"), ("hygiene", "Sanitary pads"),
    ("other", "School bags"), ("other", "Mosquito nets"), ("other", "Other essentials"),
]
POINTS = [
    # name, address, district, latitude, longitude, phone, open hours
    ("Mirpur Community Hall (sample)", "Mirpur 10, near the stadium", "Dhaka", 23.8069, 90.3687, "01900000001", "Sat-Thu 10:00-18:00"),
    ("Dhanmondi Club Gate (sample)", "Road 8, Dhanmondi", "Dhaka", 23.7461, 90.3742, "01900000002", "Every day 09:00-20:00"),
    ("Agrabad Relief Desk (sample)", "Agrabad Commercial Area", "Chattogram", 22.3243, 91.8124, "01900000003", "Sat-Thu 10:00-17:00"),
]
# point index, item name, condition, quantity
OPENING_STOCK = [
    (0, "Blankets", "new", 60), (0, "Men's clothes", "used", 45), (0, "Children's clothes", "used", 8),
    (0, "Soap and hygiene kits", "new", 30), (1, "Winter jackets and sweaters", "used", 25), (1, "Quilts", "new", 12),
    (2, "Blankets", "used", 40), (2, "Shoes and sandals", "used", 18),
]


def seed(db: Session) -> None:
    if db.scalar(select(ItemType.id).limit(1)):
        return
    types = {}
    for category, name in ITEM_TYPES:
        types[name] = ItemType(category=category, name=name)
        db.add(types[name])
    points = [CollectionPoint(name=n, address=a, district=d, latitude=la, longitude=lo, phone=p, open_hours=h)
              for n, a, d, la, lo, p, h in POINTS]
    db.add_all(points)
    db.flush()
    admin = db.scalar(select(User).where(User.role == "admin"))
    for index, name, condition, quantity in OPENING_STOCK:
        change_stock(db, points[index].id, types[name].id, condition, quantity, reason="donation",
                     note="Opening stock (sample)", user_id=admin.id if admin else None)

    def user(email):
        return db.scalar(select(User).where(User.email == email))

    rahim, nusrat, tanvir = user("rahim@example.com"), user("nusrat@example.com"), user("tanvir@example.com")
    relief = db.scalar(select(Campaign).where(Campaign.category == "relief"))
    if rahim:  # a donation that is still on its way, linked to the flood relief campaign if it exists
        offer = DonationOffer(donor_id=rahim.id, donor_name=rahim.name, point_id=points[0].id,
                              campaign_id=relief.id if relief else None, note="I will bring them on Friday (sample)")
        offer.items = [OfferItem(item_type_id=types["Blankets"].id, condition="new", quantity=20),
                       OfferItem(item_type_id=types["Children's clothes"].id, condition="used", quantity=15)]
        db.add(offer)
    if nusrat:  # a request that is still waiting
        need = NeedRequest(user_id=nusrat.id, name=nusrat.name, phone=nusrat.phone, district="Dhaka",
                           address="Korail slum, Gulshan (sample)", people_count=5, note="Family with small children")
        need.items = [NeedItem(item_type_id=types["Blankets"].id, quantity=3),
                      NeedItem(item_type_id=types["Children's clothes"].id, quantity=6)]
        db.add(need)
    if tanvir:  # a request that was already answered
        done = NeedRequest(user_id=tanvir.id, name=tanvir.name, phone=tanvir.phone, district="Dhaka",
                           address="Mohakhali (sample)", people_count=3, status="fulfilled")
        done.items = [NeedItem(item_type_id=types["Quilts"].id, quantity=2)]
        db.add(done)
        db.flush()
        handed = Distribution(point_id=points[1].id, need_id=done.id, beneficiary_name=tanvir.name,
                              beneficiary_phone=tanvir.phone, people_count=3, distributed_by=admin.id if admin else None)
        handed.items = [DistributionItem(item_type_id=types["Quilts"].id, condition="new", quantity=2)]
        db.add(handed)
        db.flush()
        change_stock(db, points[1].id, types["Quilts"].id, "new", -2, reason="distribution",
                     note=f"Given to {tanvir.name}", reference_id=handed.id, user_id=admin.id if admin else None)
