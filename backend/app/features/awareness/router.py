from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_optional_user, require_admin
from ...core.ratelimit import RateLimit
from ...models import User
from . import schemas, service
from .models import Article, SupportResource

router = APIRouter(prefix="/awareness")


# ================= Articles =================
@router.get("/articles", response_model=list[schemas.ArticleBrief], tags=["Awareness articles"])
def list_articles(category: str = "", audience: str = "", search: str = "", include_drafts: bool = False,
                  user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    query = select(Article).order_by(Article.id).limit(100)
    if not (include_drafts and user and user.role == "admin"):
        query = query.where(Article.is_published)
    if category:
        query = query.where(Article.category == category)
    if audience:
        query = query.where(or_(Article.audience.icontains(audience, autoescape=True), Article.audience == "all"))
    if search:
        query = query.where(or_(Article.title.icontains(search, autoescape=True), Article.summary.icontains(search, autoescape=True),
                                Article.body.icontains(search, autoescape=True)))
    return [service.article_brief(a) for a in db.scalars(query)]


@router.get("/articles/{article_id}", response_model=schemas.ArticleOut, tags=["Awareness articles"])
def get_article(article_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    article = db.get(Article, article_id)
    if article is None or not (article.is_published or (user and user.role == "admin")):
        raise HTTPException(404, "Article not found")
    return service.article_out(article)


@router.post("/articles", response_model=schemas.ArticleOut, status_code=201, tags=["Awareness articles"])
def create_article(data: schemas.ArticleIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    article = Article(**data.model_dump(), created_by=admin.id)
    db.add(article)
    db.commit()
    return service.article_out(article)


@router.put("/articles/{article_id}", response_model=schemas.ArticleOut, tags=["Awareness articles"])
def update_article(article_id: int, data: schemas.ArticleIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    article = db.get(Article, article_id)
    if article is None:
        raise HTTPException(404, "Article not found")
    for key, value in data.model_dump().items():
        setattr(article, key, value)
    db.commit()
    return service.article_out(article)


@router.delete("/articles/{article_id}", status_code=204, tags=["Awareness articles"])
def delete_article(article_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    article = db.get(Article, article_id)
    if article is None:
        raise HTTPException(404, "Article not found")
    db.delete(article)
    db.commit()


# ================= Support resources =================
@router.get("/resources", response_model=list[schemas.ResourceOut], tags=["Support resources"])
def list_resources(kind: str = "", include_hidden: bool = False, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    query = select(SupportResource).order_by((SupportResource.kind == "emergency").desc(), SupportResource.name).limit(200)
    if not (include_hidden and user and user.role == "admin"):
        query = query.where(SupportResource.is_active)
    if kind:
        query = query.where(SupportResource.kind == kind)
    return [service.resource_out(r) for r in db.scalars(query)]


def find_resource(db: Session, resource_id: int) -> SupportResource:
    resource = db.get(SupportResource, resource_id)
    if resource is None:
        raise HTTPException(404, "Resource not found")
    return resource


@router.post("/resources", response_model=schemas.ResourceOut, status_code=201, tags=["Support resources"])
def create_resource(data: schemas.ResourceIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    resource = SupportResource(**data.model_dump())  # new entries are unverified until an admin checks them
    db.add(resource)
    db.commit()
    return service.resource_out(resource)


@router.put("/resources/{resource_id}", response_model=schemas.ResourceOut, tags=["Support resources"])
def update_resource(resource_id: int, data: schemas.ResourceIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    resource = find_resource(db, resource_id)
    changed = any(getattr(resource, key) != value for key, value in data.model_dump().items() if key in ("name", "phone", "website", "area", "hours"))
    for key, value in data.model_dump().items():
        setattr(resource, key, value)
    if changed:  # changed details must be checked again
        resource.is_verified, resource.verified_at = False, None
    db.commit()
    return service.resource_out(resource)


@router.post("/resources/{resource_id}/verify", response_model=schemas.ResourceOut, tags=["Support resources"])
def verify_resource(resource_id: int, verified: bool = True, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    """An admin confirms (or withdraws) that the name, phone number and details were checked and are correct."""
    resource = find_resource(db, resource_id)
    resource.is_verified = verified
    resource.verified_at = datetime.now(timezone.utc) if verified else None
    db.commit()
    return service.resource_out(resource)


@router.delete("/resources/{resource_id}", status_code=204, tags=["Support resources"])
def delete_resource(resource_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    db.delete(find_resource(db, resource_id))
    db.commit()


# ================= AI helpers (public, nothing is stored) =================
@router.post("/personalize", response_model=schemas.PersonalizeOut, tags=["Awareness AI"], dependencies=[Depends(RateLimit(8, 600))])
def personalize(data: schemas.PersonalizeIn, db: Session = Depends(get_db)):
    """Groq picks the articles that suit the reader and writes a short message based on them. Nothing is saved."""
    return service.personalize(db, data)


@router.post("/find-help", response_model=schemas.FindHelpOut, tags=["Awareness AI"], dependencies=[Depends(RateLimit(8, 600))])
def find_help(data: schemas.FindHelpIn, db: Session = Depends(get_db)):
    """Groq picks the support resources that fit what the person describes. Emergency numbers are always included. Nothing is saved."""
    return service.find_help(db, data)
