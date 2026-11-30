"""Member management: an admin searches members, chooses volunteers and removes accounts."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..core.accounts import delete_user
from ..core.database import get_db
from ..core.deps import require_admin

router = APIRouter(prefix="/users", tags=["Members"])


@router.get("", response_model=list[schemas.UserOut])
def list_members(
    search: str = "",
    district: str = "",
    volunteer: bool | None = None,
    _: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = select(models.User).order_by(models.User.name)
    if search:
        query = query.where(
            or_(
                models.User.name.icontains(search, autoescape=True),
                models.User.email.icontains(search, autoescape=True),
                models.User.phone.icontains(search, autoescape=True),
            )
        )
    if district:
        query = query.where(models.User.district == district)
    if volunteer is not None:
        query = query.where(models.User.is_volunteer.is_(volunteer))
    return db.scalars(query.limit(200)).all()


@router.patch("/{user_id}", response_model=schemas.UserOut)
def update_member(
    user_id: int,
    data: schemas.UserAdminUpdate,
    admin: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    member = db.get(models.User, user_id)
    if not member:
        raise HTTPException(404, "Member not found")
    if member.id == admin.id and data.role == "member":
        raise HTTPException(400, "You cannot remove your own admin role")
    for key, value in data.model_dump(exclude_none=True).items():
        setattr(member, key, value)
    db.commit()
    db.refresh(member)
    return member


@router.delete("/{user_id}", status_code=204)
def delete_member(
    user_id: int,
    admin: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    member = db.get(models.User, user_id)
    if not member:
        raise HTTPException(404, "Member not found")
    if member.id == admin.id:
        raise HTTPException(400, "Delete your own account from the Profile page")
    delete_user(db, member)
