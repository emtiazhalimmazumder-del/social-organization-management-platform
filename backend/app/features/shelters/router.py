from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_user, require_admin
from ...core.geo import distance_km
from ...core.ratelimit import RateLimit
from ...models import User
from . import schemas, service, weather
from .models import AssistanceRequest, DisasterAlert, Shelter
from .places import DISTRICT_COORDINATES

router = APIRouter()


def find_shelter(db: Session, shelter_id: int) -> Shelter:
    shelter = db.get(Shelter, shelter_id)
    if shelter is None:
        raise HTTPException(404, "Shelter not found")
    return shelter


def is_responder(user: User) -> bool:
    return user.role == "admin" or user.is_volunteer


# ---------- Shelters ----------
@router.get("/shelters", response_model=list[schemas.ShelterOut], tags=["Shelters"])
def list_shelters(
    district: str = "",
    disaster_type: str = "",
    status: str = "all",
    search: str = "",
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    """With lat and lng, results include the distance and the nearest come first."""
    query = select(Shelter).order_by(Shelter.name)
    if district:
        query = query.where(Shelter.district == district)
    if disaster_type:
        query = query.where(Shelter.disaster_types.contains(disaster_type, autoescape=True))
    if status != "all":
        query = query.where(Shelter.status == status)
    if search:
        query = query.where(or_(Shelter.name.icontains(search, autoescape=True),
                                Shelter.address.icontains(search, autoescape=True)))
    origin = (lat, lng) if lat is not None and lng is not None else None
    result = [service.shelter_out(s, origin) for s in db.scalars(query)]
    if origin:
        if radius_km:
            result = [s for s in result if s["distance_km"] <= radius_km]
        result.sort(key=lambda s: s["distance_km"])
    return result


@router.get("/shelters/{shelter_id}", response_model=schemas.ShelterOut, tags=["Shelters"])
def get_shelter(shelter_id: int, db: Session = Depends(get_db)):
    return service.shelter_out(find_shelter(db, shelter_id))


def apply_shelter(shelter: Shelter, data: schemas.ShelterIn) -> None:
    values = data.model_dump()
    values["disaster_types"] = ",".join(dict.fromkeys(values["disaster_types"]))
    for key, value in values.items():
        setattr(shelter, key, value)


@router.post("/shelters", response_model=schemas.ShelterOut, status_code=201, tags=["Shelters"])
def create_shelter(data: schemas.ShelterIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    shelter = Shelter()
    apply_shelter(shelter, data)
    db.add(shelter)
    db.commit()
    return service.shelter_out(shelter)


@router.put("/shelters/{shelter_id}", response_model=schemas.ShelterOut, tags=["Shelters"])
def update_shelter(
    shelter_id: int, data: schemas.ShelterIn,
    _: User = Depends(require_admin), db: Session = Depends(get_db),
):
    shelter = find_shelter(db, shelter_id)
    apply_shelter(shelter, data)
    db.commit()
    return service.shelter_out(shelter)


@router.delete("/shelters/{shelter_id}", status_code=204, tags=["Shelters"])
def delete_shelter(shelter_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    db.delete(find_shelter(db, shelter_id))
    db.commit()


# ---------- Emergency assistance ----------
def assistance_out(item: AssistanceRequest, user: User) -> dict:
    fields = ("id", "name", "phone", "assistance_type", "people_count", "latitude", "longitude",
              "description", "status", "response_note", "created_at")
    data = {f: getattr(item, f) for f in fields}
    s = item.shelter
    data["shelter"] = s and {
        "id": s.id, "name": s.name, "contact_phone": s.contact_phone, "latitude": s.latitude,
        "longitude": s.longitude,
        "distance_km": round(distance_km(item.latitude, item.longitude, s.latitude, s.longitude), 2),
    }
    data["mine"] = item.user_id == user.id
    return data


@router.post("/assistance-requests", response_model=schemas.AssistanceOut, status_code=201,
             tags=["Emergency Assistance"], dependencies=[Depends(RateLimit(10, 600))])
def request_assistance(
    data: schemas.AssistanceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """The nearest open shelter within 50 km that has enough space is assigned automatically."""
    item = AssistanceRequest(**data.model_dump(), user_id=user.id)
    nearest = service.nearest_shelters(db, data.latitude, data.longitude, space_needed=data.people_count)
    if nearest:
        item.shelter_id = nearest[0]["id"]
        item.status = "assigned"
    db.add(item)
    db.commit()
    return assistance_out(item, user)


@router.get("/assistance-requests", response_model=list[schemas.AssistanceOut], tags=["Emergency Assistance"])
def list_assistance(
    status: str = "",
    mine: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Volunteers and admins see every request; other members see their own."""
    query = select(AssistanceRequest).order_by(AssistanceRequest.id.desc())
    if mine or not is_responder(user):
        query = query.where(AssistanceRequest.user_id == user.id)
    if status:
        query = query.where(AssistanceRequest.status == status)
    return [assistance_out(item, user) for item in db.scalars(query.limit(200))]


@router.patch("/assistance-requests/{request_id}", response_model=schemas.AssistanceOut,
              tags=["Emergency Assistance"])
def update_assistance(
    request_id: int,
    data: schemas.AssistanceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(AssistanceRequest, request_id)
    if item is None or not (is_responder(user) or item.user_id == user.id):
        raise HTTPException(404, "Assistance request not found")
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if not is_responder(user) and changes != {"status": "cancelled"}:
        raise HTTPException(403, "You can only cancel your own request")
    if not is_responder(user) and item.status in ("resolved", "cancelled"):
        raise HTTPException(400, "This request is already closed")
    if "shelter_id" in changes:
        find_shelter(db, changes["shelter_id"])
    for key, value in changes.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return assistance_out(item, user)


# ---------- Preparedness alerts and weather ----------
@router.get("/alerts", response_model=list[schemas.AlertOut], tags=["Disaster Alerts"])
def list_alerts(
    district: str = "", severity: str = "", include_expired: bool = False, db: Session = Depends(get_db)
):
    """Alerts for a district also include the country-wide ones."""
    query = select(DisasterAlert).order_by(DisasterAlert.id.desc())
    if district:
        query = query.where(or_(DisasterAlert.district == district, DisasterAlert.district.is_(None)))
    if severity:
        query = query.where(DisasterAlert.severity == severity)
    if not include_expired:
        query = query.where(or_(DisasterAlert.expires_on.is_(None), DisasterAlert.expires_on >= date.today()))
    return db.scalars(query.limit(100)).all()


@router.post("/alerts", response_model=schemas.AlertOut, status_code=201, tags=["Disaster Alerts"])
def create_alert(data: schemas.AlertIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    alert = DisasterAlert(**data.model_dump())
    db.add(alert)
    db.commit()
    return alert


@router.delete("/alerts/{alert_id}", status_code=204, tags=["Disaster Alerts"])
def delete_alert(alert_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    alert = db.get(DisasterAlert, alert_id)
    if alert is None:
        raise HTTPException(404, "Alert not found")
    db.delete(alert)
    db.commit()


@router.get("/weather", tags=["Weather"], dependencies=[Depends(RateLimit(60, 600))])
def weather_forecast(
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    district: str = "",
):
    place = ""
    if lat is not None and lng is not None:
        query = f"{lat:.3f},{lng:.3f}"
    elif district:
        if district not in DISTRICT_COORDINATES:
            raise HTTPException(422, "Choose a district from the list")
        latitude, longitude = DISTRICT_COORDINATES[district]
        query, place = f"{latitude},{longitude}", f"{district}, Bangladesh"
    else:
        raise HTTPException(422, "Send lat and lng, or a district")
    try:
        result = weather.get_weather(query)
    except weather.WeatherError as error:
        raise HTTPException(error.status, str(error)) from None
    # The service names the nearest village; for a district search show the district.
    return {**result, "location": place} if place else result
