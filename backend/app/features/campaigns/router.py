import csv
import io
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import distinct, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ...core.database import get_db
from ...core.deps import get_current_user, require_admin
from ...core.ratelimit import RateLimit
from ...models import User
from . import schemas, service
from .models import Campaign, Donation

router = APIRouter()

BANGLADESH = timezone(timedelta(hours=6))  # Bangladesh has no daylight saving time
# The calendar day of a donation in Bangladesh time, used for date filters and daily totals.
LOCAL_DAY = func.date(func.timezone("Asia/Dhaka", Donation.created_at))


def find_campaign(db: Session, campaign_id: int) -> Campaign:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(404, "Campaign not found")
    return campaign


# ---------- Campaigns ----------
@router.get("/campaigns", response_model=list[schemas.CampaignOut], tags=["Campaigns"])
def list_campaigns(
    status: str = "active",
    category: str = "",
    search: str = "",
    db: Session = Depends(get_db),
):
    query = select(Campaign).order_by(Campaign.id.desc()).limit(100)
    if status != "all":
        query = query.where(Campaign.status == status)
    if category:
        query = query.where(Campaign.category == category)
    if search:
        query = query.where(or_(Campaign.title.icontains(search, autoescape=True),
                                Campaign.description.icontains(search, autoescape=True)))
    campaigns = db.scalars(query).all()
    totals = service.progress(db, campaigns)
    return [service.campaign_out(c, *totals.get(c.id, (0, 0))) for c in campaigns]


@router.get("/campaigns/{campaign_id}", response_model=schemas.CampaignDetail, tags=["Campaigns"])
def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    campaign = find_campaign(db, campaign_id)
    raised, count = service.progress(db, [campaign]).get(campaign.id, (0, 0))
    recent = db.scalars(
        select(Donation).where(Donation.campaign_id == campaign.id, Donation.status == "confirmed")
        .order_by(Donation.id.desc()).limit(10)
    )
    donors = [{"name": "Anonymous" if d.is_anonymous else d.donor_name, "amount": d.amount,
               "message": d.message, "created_at": d.created_at} for d in recent]
    return {**service.campaign_out(campaign, raised, count), "recent_donors": donors}


@router.post("/campaigns", response_model=schemas.CampaignOut, status_code=201, tags=["Campaigns"])
def create_campaign(data: schemas.CampaignIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    campaign = Campaign(**data.model_dump(), created_by=admin.id)
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return service.campaign_out(campaign, 0, 0)


@router.put("/campaigns/{campaign_id}", response_model=schemas.CampaignOut, tags=["Campaigns"])
def update_campaign(
    campaign_id: int, data: schemas.CampaignIn,
    _: User = Depends(require_admin), db: Session = Depends(get_db),
):
    campaign = find_campaign(db, campaign_id)
    for key, value in data.model_dump().items():
        setattr(campaign, key, value)
    db.commit()
    raised, count = service.progress(db, [campaign]).get(campaign.id, (0, 0))
    return service.campaign_out(campaign, raised, count)


@router.patch("/campaigns/{campaign_id}/status", response_model=schemas.CampaignOut, tags=["Campaigns"])
def change_campaign_status(
    campaign_id: int, data: schemas.CampaignStatusIn,
    _: User = Depends(require_admin), db: Session = Depends(get_db),
):
    campaign = find_campaign(db, campaign_id)
    campaign.status = data.status
    db.commit()
    raised, count = service.progress(db, [campaign]).get(campaign.id, (0, 0))
    return service.campaign_out(campaign, raised, count)


@router.delete("/campaigns/{campaign_id}", status_code=204, tags=["Campaigns"])
def delete_campaign(campaign_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    campaign = find_campaign(db, campaign_id)
    if db.scalar(select(Donation.id).where(Donation.campaign_id == campaign.id).limit(1)):
        raise HTTPException(409, "This campaign has donations, so it cannot be deleted. Close it instead.")
    db.delete(campaign)
    db.commit()


# ---------- Donations ----------
@router.post("/campaigns/{campaign_id}/donations", response_model=schemas.DonationOut, status_code=201,
             tags=["Donations"], dependencies=[Depends(RateLimit(10, 600))])
def donate(
    campaign_id: int, data: schemas.DonationIn,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Records the donation as pending. An admin confirms it after checking the payment."""
    campaign = find_campaign(db, campaign_id)
    if not service.is_open(campaign):
        raise HTTPException(400, "This campaign is not accepting donations")
    values = data.model_dump()
    if values["transaction_ref"]:
        values["transaction_ref"] = " ".join(values["transaction_ref"].upper().split())
    donation = Donation(**values, campaign_id=campaign.id, donor_id=user.id, donor_name=user.name)
    db.add(donation)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This transaction ID has already been submitted") from None
    db.refresh(donation)
    return service.donation_out(donation)


@router.get("/donations/mine", response_model=list[schemas.DonationOut], tags=["Donations"])
def my_donations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = (select(Donation).options(selectinload(Donation.campaign))
             .where(Donation.donor_id == user.id).order_by(Donation.id.desc()).limit(200))
    return [service.donation_out(d) for d in db.scalars(query)]


def donation_filters(query, campaign_id, status, method, search, date_from, date_to):
    if campaign_id:
        query = query.where(Donation.campaign_id == campaign_id)
    if status:
        query = query.where(Donation.status == status)
    if method:
        query = query.where(Donation.method == method)
    if search:
        query = query.where(or_(Donation.donor_name.icontains(search, autoescape=True),
                                Donation.transaction_ref.icontains(search, autoescape=True)))
    if date_from:
        query = query.where(LOCAL_DAY >= date_from)
    if date_to:
        query = query.where(LOCAL_DAY <= date_to)
    return query


def admin_rows(db, campaign_id, status, method, search, date_from, date_to, limit):
    query = (select(Donation, User.email, User.phone).options(selectinload(Donation.campaign))
             .outerjoin(User, Donation.donor_id == User.id).order_by(Donation.id.desc()).limit(limit))
    query = donation_filters(query, campaign_id, status, method, search, date_from, date_to)
    return db.execute(query).all()


@router.get("/donations", response_model=list[schemas.DonationAdminOut], tags=["Donations"])
def list_donations(
    campaign_id: int | None = None, status: str = "", method: str = "", search: str = "",
    date_from: date | None = None, date_to: date | None = None,
    _: User = Depends(require_admin), db: Session = Depends(get_db),
):
    rows = admin_rows(db, campaign_id, status, method, search, date_from, date_to, 500)
    return [{**service.donation_out(d), "donor_email": email, "donor_phone": phone} for d, email, phone in rows]


@router.get("/donations/{donation_id}", response_model=schemas.DonationOut, tags=["Donations"])
def get_donation(donation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    donation = db.get(Donation, donation_id)
    if donation is None or not (donation.donor_id == user.id or user.role == "admin"):
        raise HTTPException(404, "Donation not found")
    return service.donation_out(donation)


@router.patch("/donations/{donation_id}", response_model=schemas.DonationOut, tags=["Donations"])
def decide_donation(
    donation_id: int, data: schemas.DecisionIn, background: BackgroundTasks,
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    """Confirm or reject a pending donation. The decision is final."""
    donation = db.get(Donation, donation_id)
    if donation is None:
        raise HTTPException(404, "Donation not found")
    if donation.status != "pending":
        raise HTTPException(409, f"This donation was already {donation.status}")
    donation.status = data.status
    donation.admin_note = data.admin_note
    donation.decided_at = datetime.now(timezone.utc)
    donation.decided_by = admin.id
    db.commit()
    if data.status == "confirmed":
        background.add_task(service.send_receipt, donation.id)
    return service.donation_out(donation)


# ---------- Reports (admin) ----------
def report_range(date_from: date | None, date_to: date | None) -> tuple[date, date]:
    end = date_to or datetime.now(BANGLADESH).date()
    start = date_from or end - timedelta(days=29)
    if start > end:
        raise HTTPException(422, "The start date is after the end date")
    if (end - start).days > 366:
        raise HTTPException(422, "Choose a period of at most one year")
    return start, end


@router.get("/donation-reports/summary", tags=["Donation reports"])
def report_summary(
    campaign_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
    _: User = Depends(require_admin), db: Session = Depends(get_db),
):
    start, end = report_range(date_from, date_to)

    def scope(query):
        query = query.where(LOCAL_DAY >= start, LOCAL_DAY <= end)
        return query.where(Donation.campaign_id == campaign_id) if campaign_id else query

    confirmed = [Donation.status == "confirmed"]
    raised, count, donors = db.execute(scope(select(
        func.coalesce(func.sum(Donation.amount), 0), func.count(Donation.id), func.count(distinct(Donation.donor_id))
    ).where(*confirmed))).one()
    pending_count, pending_amount = db.execute(scope(select(
        func.count(Donation.id), func.coalesce(func.sum(Donation.amount), 0)).where(Donation.status == "pending"))).one()
    rejected = db.scalar(scope(select(func.count(Donation.id)).where(Donation.status == "rejected")))

    by_method = [{"method": m, "amount": int(a), "count": c} for m, a, c in db.execute(
        scope(select(Donation.method, func.sum(Donation.amount), func.count(Donation.id)).where(*confirmed)
              .group_by(Donation.method).order_by(func.sum(Donation.amount).desc())))]

    per_day = {day: (int(a), c) for day, a, c in db.execute(
        scope(select(LOCAL_DAY, func.sum(Donation.amount), func.count(Donation.id)).where(*confirmed).group_by(LOCAL_DAY)))}
    by_day = []
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        amount, number = per_day.get(day, (0, 0))
        by_day.append({"date": day, "amount": amount, "count": number})

    campaigns = db.scalars(select(Campaign).order_by(Campaign.id)).all()
    if campaign_id:
        campaigns = [c for c in campaigns if c.id == campaign_id]
    alltime = service.progress(db, campaigns)
    period = {cid: (int(a), c) for cid, a, c in db.execute(scope(
        select(Donation.campaign_id, func.sum(Donation.amount), func.count(Donation.id)).where(*confirmed)
        .group_by(Donation.campaign_id)))}
    by_campaign = [{
        "id": c.id, "title": c.title, "goal_amount": c.goal_amount, "status": c.status,
        "total_raised": alltime.get(c.id, (0, 0))[0], "period_raised": period.get(c.id, (0, 0))[0],
        "period_count": period.get(c.id, (0, 0))[1],
    } for c in campaigns]

    top = db.execute(scope(
        select(Donation.donor_name, func.sum(Donation.amount), func.count(Donation.id))
        .where(*confirmed, Donation.is_anonymous.is_(False)).group_by(Donation.donor_id, Donation.donor_name)
        .order_by(func.sum(Donation.amount).desc()).limit(5)))
    anonymous = db.execute(scope(select(func.coalesce(func.sum(Donation.amount), 0), func.count(Donation.id))
                                 .where(*confirmed, Donation.is_anonymous.is_(True)))).one()
    return {
        "period": {"from": start, "to": end},
        "totals": {"raised": int(raised), "donations": count, "donors": donors,
                   "average": round(raised / count) if count else 0,
                   "pending_count": pending_count, "pending_amount": int(pending_amount), "rejected_count": rejected},
        "by_campaign": by_campaign, "by_method": by_method, "by_day": by_day,
        "top_donors": [{"name": n, "amount": int(a), "count": c} for n, a, c in top],
        "anonymous": {"amount": int(anonymous[0]), "count": anonymous[1]},
    }


@router.get("/donation-reports/donations.csv", tags=["Donation reports"])
def export_donations(
    campaign_id: int | None = None, status: str = "", method: str = "", search: str = "",
    date_from: date | None = None, date_to: date | None = None,
    _: User = Depends(require_admin), db: Session = Depends(get_db),
):
    """The donations list as a CSV file that opens in Excel or Google Sheets."""
    rows = admin_rows(db, campaign_id, status, method, search, date_from, date_to, 5000)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Receipt no", "Date", "Campaign", "Donor", "Anonymous", "Email", "Phone", "Amount (Tk)",
                     "Method", "Transaction ID", "Status", "Admin note"])
    for d, email, phone in rows:
        writer.writerow([service.csv_safe(v) for v in (
            service.receipt_no(d) or "", d.created_at.astimezone(BANGLADESH).strftime("%Y-%m-%d %H:%M"),
            d.campaign.title, d.donor_name, "yes" if d.is_anonymous else "no", email, phone, d.amount,
            d.method, d.transaction_ref, d.status, d.admin_note)])
    body = "﻿" + buffer.getvalue()  # the BOM lets Excel show Bengali names correctly
    return StreamingResponse(iter([body]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": 'attachment; filename="donations.csv"'})
