"""Campaign progress, donation formatting, receipts and CSV helpers."""
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.database import SessionLocal
from ...core.email import email_layout, send_email
from ...models import User
from .models import Campaign, Donation


def receipt_no(donation: Donation) -> str | None:
    return f"DN-{donation.id:06d}" if donation.status == "confirmed" else None


def progress(db: Session, campaigns: list[Campaign]) -> dict[int, tuple[int, int]]:
    """{campaign id: (confirmed amount, confirmed donations)} in one query."""
    if not campaigns:
        return {}
    rows = db.execute(
        select(Donation.campaign_id, func.coalesce(func.sum(Donation.amount), 0), func.count(Donation.id))
        .where(Donation.status == "confirmed", Donation.campaign_id.in_([c.id for c in campaigns]))
        .group_by(Donation.campaign_id)
    )
    return {campaign_id: (int(total), count) for campaign_id, total, count in rows}


def is_open(campaign: Campaign) -> bool:
    return campaign.status == "active" and (campaign.deadline is None or campaign.deadline >= date.today())


def campaign_out(campaign: Campaign, raised: int, count: int) -> dict:
    return {
        "id": campaign.id, "title": campaign.title, "description": campaign.description,
        "category": campaign.category, "goal_amount": campaign.goal_amount,
        "raised_amount": raised, "donations_count": count,
        "percent": round(raised * 100 / campaign.goal_amount),
        "deadline": campaign.deadline,
        "days_left": (campaign.deadline - date.today()).days if campaign.deadline else None,
        "status": campaign.status, "is_open": is_open(campaign),
        "payment_info": campaign.payment_info, "created_at": campaign.created_at,
    }


def donation_out(donation: Donation) -> dict:
    return {
        "id": donation.id, "campaign_id": donation.campaign_id, "campaign_title": donation.campaign.title,
        "donor_name": donation.donor_name, "is_anonymous": donation.is_anonymous, "amount": donation.amount,
        "method": donation.method, "transaction_ref": donation.transaction_ref, "message": donation.message,
        "status": donation.status, "admin_note": donation.admin_note, "created_at": donation.created_at,
        "decided_at": donation.decided_at, "receipt_no": receipt_no(donation),
    }


def csv_safe(value) -> str:
    """Stops spreadsheet programs from running a cell as a formula (for example one starting with =)."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def send_receipt(donation_id: int) -> None:
    """E-mails the donor a receipt once the donation is confirmed. Runs after the response is sent."""
    with SessionLocal() as db:
        donation = db.get(Donation, donation_id)
        donor = db.get(User, donation.donor_id) if donation and donation.donor_id else None
        if donation is None or donor is None or donation.status != "confirmed":
            return
        html = email_layout(
            f"Donation receipt {receipt_no(donation)}",
            f"Thank you, {donor.name}. Your donation has been received and confirmed.",
            [
                ("Campaign", donation.campaign.title),
                ("Amount", f"Tk {donation.amount:,}"),
                ("Method", donation.method.title()),
                ("Transaction ID", donation.transaction_ref or "Cash"),
                ("Date", donation.created_at.strftime("%d %b %Y")),
            ],
            ("View your receipt", f"{settings.app_url}/features/campaigns/receipt.html?id={donation.id}"),
        )
        send_email(donor.email, f"Donation receipt {receipt_no(donation)}", html)
