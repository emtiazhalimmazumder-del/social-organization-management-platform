"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import CampaignMember, PlantedTree, TreeCampaign


def stats(db: Session, user) -> list[dict]:
    mine = db.scalar(select(func.coalesce(func.sum(PlantedTree.quantity), 0)).where(PlantedTree.user_id == user.id))
    total = db.scalar(select(func.coalesce(func.sum(PlantedTree.quantity), 0)))
    result = [{"label": "Trees planted by everyone", "value": total}]
    if mine:
        result.append({"label": "Trees I planted", "value": mine})
    return result


def activity(db: Session, user) -> list[dict]:
    joined = select(CampaignMember.campaign_id).where(CampaignMember.user_id == user.id)
    return [{"text": f"Tree campaign: {c.title}", "time": c.created_at, "link": "/features/trees/"}
            for c in db.scalars(select(TreeCampaign).where(TreeCampaign.status == "active", TreeCampaign.id.in_(joined))
                                .order_by(TreeCampaign.id.desc()).limit(2))]
