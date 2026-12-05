"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import DonationOffer, NeedRequest, Stock
from .service import is_staff


def stats(db: Session, user) -> list[dict]:
    in_stock = db.scalar(select(func.coalesce(func.sum(Stock.quantity), 0)))
    result = [{"label": "Essentials in stock", "value": in_stock}]
    if is_staff(user):
        result.append({"label": "Donations to receive",
                       "value": db.scalar(select(func.count(DonationOffer.id)).where(DonationOffer.status == "pledged"))})
        result.append({"label": "Help requests waiting",
                       "value": db.scalar(select(func.count(NeedRequest.id)).where(NeedRequest.status == "pending"))})
    else:
        result.append({"label": "My pledged donations",
                       "value": db.scalar(select(func.count(DonationOffer.id))
                                          .where(DonationOffer.donor_id == user.id, DonationOffer.status == "pledged"))})
    return result


def activity(db: Session, user) -> list[dict]:
    offers = select(DonationOffer).order_by(DonationOffer.id.desc()).limit(4)
    needs = select(NeedRequest).order_by(NeedRequest.id.desc()).limit(4)
    if not is_staff(user):
        offers = offers.where(DonationOffer.donor_id == user.id)
        needs = needs.where(NeedRequest.user_id == user.id)
    link = "/features/essentials/manage.html" if is_staff(user) else "/features/essentials/#activity"
    items = [{"text": f"Essentials donation by {o.donor_name} is {o.status}", "time": o.received_at or o.created_at,
              "link": link} for o in db.scalars(offers)]
    items += [{"text": f"Help request for essentials by {n.name} is {n.status}", "time": n.closed_at or n.created_at,
               "link": link} for n in db.scalars(needs)]
    return items
