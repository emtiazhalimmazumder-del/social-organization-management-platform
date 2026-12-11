from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ...core import ai
from ...core.database import get_db
from ...core.deps import get_current_user, get_optional_user, require_admin
from ...core.ratelimit import RateLimit
from ...core.uploads import clean_image, delete_image, read_upload, save_image
from ...models import User
from . import schemas, service
from .models import CampaignMember, PlantedTree, TreeCampaign, TreeCheck

router = APIRouter(prefix="/trees")
MAX_TREES_PER_DAY = 100  # trees one member may register in a day, so a mistake or abuse cannot flood the numbers


def find_campaign(db: Session, campaign_id: int) -> TreeCampaign:
    campaign = db.get(TreeCampaign, campaign_id)
    if campaign is None:
        raise HTTPException(404, "Campaign not found")
    return campaign


def member_counts(db: Session) -> dict[int, int]:
    return dict(db.execute(select(CampaignMember.campaign_id, func.count(CampaignMember.id)).group_by(CampaignMember.campaign_id)).all())


def joined_ids(db: Session, user: User | None) -> set[int]:
    if user is None:
        return set()
    return set(db.scalars(select(CampaignMember.campaign_id).where(CampaignMember.user_id == user.id)))


def campaign_view(db: Session, campaigns: list[TreeCampaign], user: User | None) -> list[dict]:
    numbers, members, joined = service.progress(db), member_counts(db), joined_ids(db, user)
    return [service.campaign_out(c, numbers, members, joined) for c in campaigns]


# ================= Campaigns =================
@router.get("/campaigns", response_model=list[schemas.CampaignOut], tags=["Tree campaigns"])
def list_campaigns(status: str = "", user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    query = select(TreeCampaign).order_by(TreeCampaign.status, TreeCampaign.start_date.desc()).limit(100)
    if status:
        query = query.where(TreeCampaign.status == status)
    return campaign_view(db, list(db.scalars(query)), user)


@router.get("/campaigns/{campaign_id}", response_model=schemas.CampaignOut, tags=["Tree campaigns"])
def get_campaign(campaign_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    return campaign_view(db, [find_campaign(db, campaign_id)], user)[0]


@router.post("/campaigns", response_model=schemas.CampaignOut, status_code=201, tags=["Tree campaigns"])
def create_campaign(data: schemas.CampaignIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    campaign = TreeCampaign(**data.model_dump(), created_by=admin.id)
    db.add(campaign)
    db.commit()
    return campaign_view(db, [campaign], admin)[0]


@router.put("/campaigns/{campaign_id}", response_model=schemas.CampaignOut, tags=["Tree campaigns"])
def update_campaign(campaign_id: int, data: schemas.CampaignIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    campaign = find_campaign(db, campaign_id)
    for key, value in data.model_dump().items():
        setattr(campaign, key, value)
    db.commit()
    return campaign_view(db, [campaign], admin)[0]


@router.delete("/campaigns/{campaign_id}", status_code=204, tags=["Tree campaigns"])
def delete_campaign(campaign_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    campaign = find_campaign(db, campaign_id)
    photos = list(db.execute(select(PlantedTree.photo).where(PlantedTree.campaign_id == campaign_id)).scalars())
    photos += list(db.execute(select(TreeCheck.photo).join(PlantedTree, PlantedTree.id == TreeCheck.tree_id)
                              .where(PlantedTree.campaign_id == campaign_id, TreeCheck.photo.is_not(None))).scalars())
    db.delete(campaign)
    db.commit()
    for photo in photos:
        delete_image(photo)


@router.post("/campaigns/{campaign_id}/join", response_model=schemas.CampaignOut, status_code=201, tags=["Tree campaigns"])
def join_campaign(campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaign = find_campaign(db, campaign_id)
    if not service.is_open(campaign):
        raise HTTPException(400, "This campaign is closed")
    if campaign.id in joined_ids(db, user):
        raise HTTPException(409, "You already joined this campaign")
    db.add(CampaignMember(campaign_id=campaign_id, user_id=user.id))
    db.commit()
    return campaign_view(db, [campaign], user)[0]


@router.delete("/campaigns/{campaign_id}/join", response_model=schemas.CampaignOut, tags=["Tree campaigns"])
def leave_campaign(campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaign = find_campaign(db, campaign_id)
    member = db.scalar(select(CampaignMember).where(CampaignMember.campaign_id == campaign_id, CampaignMember.user_id == user.id))
    if member is None:
        raise HTTPException(404, "You have not joined this campaign")
    if db.scalar(select(PlantedTree.id).where(PlantedTree.campaign_id == campaign_id, PlantedTree.user_id == user.id).limit(1)):
        raise HTTPException(409, "You have registered trees in this campaign, so you cannot leave it")
    db.delete(member)
    db.commit()
    return campaign_view(db, [campaign], user)[0]


@router.get("/campaigns/{campaign_id}/leaders", response_model=list[schemas.Leader], tags=["Tree campaigns"])
def campaign_leaders(campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    find_campaign(db, campaign_id)
    return service.leaders(db, user, campaign_id)


@router.get("/campaigns/{campaign_id}/species", response_model=list[schemas.SpeciesCount], tags=["Tree campaigns"])
def campaign_species(campaign_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    find_campaign(db, campaign_id)
    rows = db.execute(select(func.lower(PlantedTree.species), func.sum(PlantedTree.quantity)).where(PlantedTree.campaign_id == campaign_id)
                      .group_by(func.lower(PlantedTree.species)).order_by(func.sum(PlantedTree.quantity).desc()).limit(10))
    return [{"species": name.title(), "trees": int(total)} for name, total in rows]


# ================= Photo identification (Gemini) =================
@router.post("/identify", response_model=schemas.IdentifyOut, tags=["Planted trees"], dependencies=[Depends(RateLimit(10, 600))])
def identify_species(photo: UploadFile = File(...), _: User = Depends(get_current_user)):
    """Gemini looks at a photo and suggests the species. Nothing is saved. The member decides what to register."""
    jpeg = clean_image(read_upload(photo))  # checked, upright, and stripped of location data before it leaves this server
    try:
        result = service.identify(jpeg)
    except ai.AIError as error:
        raise HTTPException(error.status if error.status in (429, 503) else 502, error.message) from None
    return result.model_dump()


# ================= Planted trees =================
def find_tree(db: Session, tree_id: int) -> PlantedTree:
    tree = db.scalar(select(PlantedTree).where(PlantedTree.id == tree_id).options(selectinload(PlantedTree.checks)))
    if tree is None:
        raise HTTPException(404, "Tree not found")
    return tree


@router.post("", response_model=schemas.TreeOut, status_code=201, tags=["Planted trees"], dependencies=[Depends(RateLimit(30, 600))])
def register_trees(
    campaign_id: int = Form(...), species: str = Form(...), planted_on: date = Form(...), quantity: int = Form(1),
    latitude: float | None = Form(None), longitude: float | None = Form(None), notes: str = Form(""),
    ai_species: str | None = Form(None), ai_confidence: str | None = Form(None), photo: UploadFile = File(...),
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    try:
        data = schemas.TreeIn(campaign_id=campaign_id, species=species, planted_on=planted_on, quantity=quantity, latitude=latitude,
                              longitude=longitude, notes=notes, ai_species=ai_species or None, ai_confidence=ai_confidence or None)
    except ValidationError as error:
        first = error.errors()[0]
        raise HTTPException(422, f"{first['loc'][-1] if first['loc'] else 'form'}: {first['msg'].replace('Value error, ', '')}") from None
    campaign = find_campaign(db, campaign_id)
    if not service.is_open(campaign):
        raise HTTPException(400, "This campaign is closed")
    if campaign.id not in joined_ids(db, user):
        raise HTTPException(403, "Join the campaign first")
    if data.planted_on < campaign.start_date or (campaign.end_date and data.planted_on > campaign.end_date):
        raise HTTPException(422, "The planting date is outside the dates of this campaign")
    today_total = db.scalar(select(func.coalesce(func.sum(PlantedTree.quantity), 0)).where(
        PlantedTree.user_id == user.id, func.date(PlantedTree.created_at) == func.current_date()))
    if today_total + data.quantity > MAX_TREES_PER_DAY:
        raise HTTPException(429, f"You can register at most {MAX_TREES_PER_DAY} trees a day")
    path = save_image(clean_image(read_upload(photo)), "trees")
    tree = PlantedTree(campaign_id=campaign_id, user_id=user.id, user_name=user.name, species=data.species, ai_species=data.ai_species,
                       ai_confidence=data.ai_confidence if data.ai_species else None, quantity=data.quantity, planted_on=data.planted_on,
                       latitude=data.latitude, longitude=data.longitude, notes=data.notes, photo=path)
    db.add(tree)
    try:
        db.commit()
    except Exception:
        delete_image(path)
        raise
    return service.tree_out(tree, user, {campaign.id: campaign.title}, with_checks=True)


@router.get("", response_model=list[schemas.TreeOut], tags=["Planted trees"])
def list_trees(campaign_id: int | None = None, mine: bool = False, status: str = "", species: str = "", limit: int = 60, offset: int = 0,
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = select(PlantedTree).order_by(PlantedTree.id.desc()).limit(min(max(limit, 1), 100)).offset(max(offset, 0))
    if campaign_id:
        query = query.where(PlantedTree.campaign_id == campaign_id)
    if mine:
        query = query.where(PlantedTree.user_id == user.id)
    if status:
        query = query.where(PlantedTree.status == status)
    if species:
        query = query.where(PlantedTree.species.icontains(species, autoescape=True))
    titles = dict(db.execute(select(TreeCampaign.id, TreeCampaign.title)).all())
    return [service.tree_out(t, user, titles) for t in db.scalars(query)]


@router.get("/leaders", response_model=list[schemas.Leader], tags=["Planted trees"])
def overall_leaders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.leaders(db, user)


@router.get("/{tree_id}", response_model=schemas.TreeOut, tags=["Planted trees"])
def get_tree(tree_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tree = find_tree(db, tree_id)
    return service.tree_out(tree, user, {tree.campaign_id: find_campaign(db, tree.campaign_id).title}, with_checks=True)


@router.post("/{tree_id}/checks", response_model=schemas.TreeOut, status_code=201, tags=["Planted trees"],
             dependencies=[Depends(RateLimit(30, 600))])
def add_check(tree_id: int, status: str = Form(...), note: str = Form(""), photo: UploadFile | None = File(None),
              user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The person who planted the trees reports how they are doing. The newest report becomes the tree's status."""
    tree = find_tree(db, tree_id)
    if tree.user_id != user.id and user.role != "admin":
        raise HTTPException(403, "Only the person who planted these trees can update them")
    if status not in ("alive", "needs_care", "dead"):
        raise HTTPException(422, "status: choose alive, needs care or dead")
    note = note.strip()
    if len(note) > 300:
        raise HTTPException(422, "note: at most 300 characters")
    path = save_image(clean_image(read_upload(photo)), "trees") if photo is not None and photo.filename else None
    tree.checks.append(TreeCheck(user_id=user.id, status=status, note=note, photo=path))
    tree.status = status
    try:
        db.commit()
    except Exception:
        delete_image(path)
        raise
    return service.tree_out(tree, user, {tree.campaign_id: find_campaign(db, tree.campaign_id).title}, with_checks=True)


@router.delete("/{tree_id}", status_code=204, tags=["Planted trees"])
def delete_tree(tree_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tree = find_tree(db, tree_id)
    if tree.user_id != user.id and user.role != "admin":
        raise HTTPException(403, "Only the person who planted these trees, or an admin, can remove them")
    photos = [tree.photo] + [c.photo for c in tree.checks]
    db.delete(tree)
    db.commit()
    for photo in photos:
        delete_image(photo)
