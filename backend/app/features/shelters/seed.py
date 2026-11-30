"""Sample shelters and alerts, for demonstrations. Replace them with real data."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import DisasterAlert, Shelter

SHELTERS = [
    # name, address, district, latitude, longitude, capacity, occupancy, types
    ("Mirpur Community Shelter (sample)", "Mirpur 10", "Dhaka", 23.8069, 90.3687, 300, 40, "flood,fire"),
    ("Dhanmondi School Shelter (sample)", "Road 27, Dhanmondi", "Dhaka", 23.7550, 90.3750, 200, 0, "flood,earthquake"),
    ("Uttara College Shelter (sample)", "Sector 7, Uttara", "Dhaka", 23.8700, 90.3980, 450, 100, "flood"),
    ("Patenga Cyclone Shelter (sample)", "Patenga", "Chattogram", 22.2352, 91.7915, 800, 120, "cyclone,flood"),
    ("Kolatoli Cyclone Shelter (sample)", "Kolatoli Road", "Cox's Bazar", 21.4170, 91.9810, 600, 50, "cyclone,landslide"),
    ("Zindabazar Flood Shelter (sample)", "Zindabazar", "Sylhet", 24.8949, 91.8687, 250, 30, "flood"),
]


def seed(db: Session) -> None:
    if db.scalar(select(Shelter.id).limit(1)):
        return
    for name, address, district, lat, lng, capacity, occupancy, types in SHELTERS:
        db.add(Shelter(name=name, address=address, district=district, latitude=lat, longitude=lng,
                       capacity=capacity, occupancy=occupancy, disaster_types=types,
                       contact_phone="01900000000", facilities="Drinking water, toilets, first aid"))
    db.add(DisasterAlert(
        title="Prepare your emergency kit (sample)",
        message="Keep drinking water, dry food, medicine, a torch and important documents ready in one bag.",
        disaster_type="flood", severity="low", district=None,
    ))
