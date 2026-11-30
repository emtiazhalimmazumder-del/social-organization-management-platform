from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.geo import distance_km
from .models import Shelter


def shelter_out(shelter: Shelter, origin: tuple[float, float] | None = None) -> dict:
    fields = ("id", "name", "address", "district", "latitude", "longitude", "capacity", "occupancy",
              "contact_phone", "facilities", "status")
    data = {f: getattr(shelter, f) for f in fields}
    data["available_space"] = max(shelter.capacity - shelter.occupancy, 0)
    data["disaster_types"] = shelter.disaster_types.split(",")
    if origin:
        data["distance_km"] = round(distance_km(*origin, shelter.latitude, shelter.longitude), 2)
    return data


MAX_ASSIGN_KM = 50  # a shelter farther than this is not useful in an emergency


def nearest_shelters(db: Session, lat: float, lng: float, limit: int = 1, space_needed: int = 1) -> list[dict]:
    """Open shelters within reach that have enough free space, nearest first. Also used by other features."""
    query = select(Shelter).where(
        Shelter.status == "open", Shelter.capacity - Shelter.occupancy >= space_needed
    )
    found = [shelter_out(s, (lat, lng)) for s in db.scalars(query)]
    reachable = [s for s in found if s["distance_km"] <= MAX_ASSIGN_KM]
    return sorted(reachable, key=lambda s: s["distance_km"])[:limit]
