"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Article, SupportResource


def stats(db: Session, user) -> list[dict]:
    return [{"label": "Awareness articles", "value": db.scalar(select(func.count(Article.id)).where(Article.is_published))},
            {"label": "Support resources listed", "value": db.scalar(select(func.count(SupportResource.id)).where(SupportResource.is_active))}]


def activity(db: Session, user) -> list[dict]:
    return [{"text": f"New article: {a.title}", "time": a.created_at, "link": f"/features/awareness/?article={a.id}"}
            for a in db.scalars(select(Article).where(Article.is_published).order_by(Article.id.desc()).limit(2))]
