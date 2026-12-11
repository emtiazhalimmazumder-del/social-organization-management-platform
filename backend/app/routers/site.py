"""Dashboard data and general information used by every page."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models
from ..core.config import settings
from ..core.database import get_db
from ..core.deps import get_current_user
from ..core.features import load_features
from ..core.geo import DISTRICTS

router = APIRouter(tags=["Site"])


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/meta")
def meta():
    """Menu entries, districts and which external services are configured."""
    return {
        "features": [
            {"key": f.KEY, "title": f.TITLE, "description": f.DESCRIPTION, "page": f.PAGE}
            for f in load_features()
        ],
        "districts": DISTRICTS,
        # The Maps key is used by the browser, so it is public by design.
        "maps": {"key": settings.google_maps_api_key, "map_id": settings.google_maps_map_id},
        "services": {
            "email": bool(settings.resend_api_key),
            "maps": bool(settings.google_maps_api_key),
            "weather": bool(settings.weather_api_key),
            "gemini": bool(settings.gemini_api_key),
            "groq": bool(settings.groq_api_key),
        },
    }


@router.get("/dashboard")
def dashboard(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    members = db.scalar(select(func.count(models.User.id)))
    volunteers = db.scalar(select(func.count(models.User.id)).where(models.User.is_volunteer))
    stats = [{"label": "Members", "value": members}, {"label": "Volunteers", "value": volunteers}]
    activity = []
    for feature in load_features():
        stats += feature.stats(db, user)
        activity += feature.activity(db, user)
    activity.sort(key=lambda item: item["time"], reverse=True)
    return {"stats": stats, "activity": activity[:10]}
