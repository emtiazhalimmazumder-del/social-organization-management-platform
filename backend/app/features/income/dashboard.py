"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Project
from .service import project_totals


def stats(db: Session, user) -> list[dict]:
    totals = project_totals(db)
    return [{"label": "Income projects running", "value": db.scalar(select(func.count(Project.id)).where(Project.status == "active"))},
            {"label": "Profit from projects (Tk)", "value": f"{totals['profit']:,.0f}"}]


def activity(db: Session, user) -> list[dict]:
    return [{"text": f"Project started: {p.name}", "time": p.created_at, "link": "/features/income/"}
            for p in db.scalars(select(Project).order_by(Project.id.desc()).limit(2))]
