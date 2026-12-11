"""Tidying up when a member account is deleted."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Material, MaterialRequest


def before_user_delete(db: Session, user) -> None:
    """Gives back the copies this member had reserved. Quiz history and registrations are removed with the account."""
    waiting = db.scalars(select(MaterialRequest).where(MaterialRequest.user_id == user.id, MaterialRequest.status == "requested"))
    for item in waiting:
        material = db.get(Material, item.material_id)
        material.copies_available = min(material.copies_available + 1, material.copies_total)
        item.status = "cancelled"
