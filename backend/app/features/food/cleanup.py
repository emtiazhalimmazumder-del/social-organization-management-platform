"""Tidying up when a member account is deleted."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ACTIVE_PICKUP, FoodListing, PickupRequest, Restaurant


def before_user_delete(db: Session, user) -> None:
    """Refuses while food is being collected for, or by, this member. Finished deliveries stay in the records."""
    as_volunteer = db.scalar(select(PickupRequest.id).where(
        PickupRequest.volunteer_id == user.id, PickupRequest.status.in_(ACTIVE_PICKUP)).limit(1))
    as_owner = db.scalar(select(PickupRequest.id).join(PickupRequest.listing).join(FoodListing.restaurant).where(
        Restaurant.user_id == user.id, PickupRequest.status.in_(ACTIVE_PICKUP)).limit(1))
    if as_volunteer or as_owner:
        raise HTTPException(400, "This account has food pickups in progress. Finish or cancel them first.")
