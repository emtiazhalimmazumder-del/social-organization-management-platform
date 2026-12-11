from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import require_admin
from ...core.ratelimit import RateLimit
from ...models import User
from . import schemas, service
from .models import BotEntry

router = APIRouter(prefix="/assistant")


@router.post("/chat", response_model=schemas.ChatOut, tags=["Assistant"], dependencies=[Depends(RateLimit(20, 300))])
def chat(data: schemas.ChatIn, db: Session = Depends(get_db)):
    """Answers a visitor's question about the organization. Open to everyone. Nothing is stored."""
    return service.chat(db, data)


@router.get("/entries", response_model=list[schemas.EntryOut], tags=["Assistant knowledge"])
def list_entries(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return list(db.scalars(select(BotEntry).order_by(BotEntry.kind, BotEntry.sort_order, BotEntry.id)))


@router.post("/entries", response_model=schemas.EntryOut, status_code=201, tags=["Assistant knowledge"])
def create_entry(data: schemas.EntryIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    entry = BotEntry(**data.model_dump())
    db.add(entry)
    db.commit()
    return entry


@router.put("/entries/{entry_id}", response_model=schemas.EntryOut, tags=["Assistant knowledge"])
def update_entry(entry_id: int, data: schemas.EntryIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    entry = db.get(BotEntry, entry_id)
    if entry is None:
        raise HTTPException(404, "Entry not found")
    for key, value in data.model_dump().items():
        setattr(entry, key, value)
    db.commit()
    return entry


@router.delete("/entries/{entry_id}", status_code=204, tags=["Assistant knowledge"])
def delete_entry(entry_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    entry = db.get(BotEntry, entry_id)
    if entry is None:
        raise HTTPException(404, "Entry not found")
    db.delete(entry)
    db.commit()
