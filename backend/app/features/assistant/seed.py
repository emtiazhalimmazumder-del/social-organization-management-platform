"""Starter knowledge for the assistant. Please edit it on the Manage page so it matches your organization:
the texts below are general examples, and the contact details are placeholders."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import BotEntry

ENTRIES = [
    ("about", "Who we are (sample)", "We are a volunteer-run social organization. We help people in need through blood donation, disaster shelters, emergency alerts, "
     "donation campaigns, food rescue, education, volunteering, tree planting and awareness work. Everything is free to use. Please edit this text to describe your organization."),
    ("procedure", "How to donate money (sample)", "Open the Donation Campaigns page and choose a campaign. Send the money by bKash, Nagad, Rocket, bank transfer or cash "
     "as shown on the campaign page, then enter the amount and the transaction ID. An admin checks the payment and confirms it. After confirmation you get a receipt, "
     "and the donation counts towards the campaign goal."),
    ("procedure", "How to register as a volunteer (sample)", "Create an account on the Register page. Then open the Volunteering page, fill in your interests and skills, and register "
     "for an activity. After the activity a volunteer marks you present and your hours are added automatically. You can also log hours you worked on your own, and an admin will approve them."),
    ("procedure", "How to donate blood (sample)", "Create an account, then open the Blood Donation page to register as a donor with your blood group and district. People who need blood can search for donors there."),
    ("faq", "Is it free to use? (sample)", "Yes. Creating an account and using every service on the website is free."),
    ("faq", "How are donations used? (sample)", "Each donation campaign explains what it will pay for. The Income Projects page also shows how our handicraft and training projects earn money for our work."),
    ("contact", "How to contact us (sample)", "Please replace this with your real details: e-mail info@example.org, phone 01XXXXXXXXX, office address: (your address). You can also use the website services directly."),
]


def seed(db: Session) -> None:
    if db.scalar(select(BotEntry.id).limit(1)):
        return
    for order, (kind, title, content) in enumerate(ENTRIES):
        db.add(BotEntry(kind=kind, title=title, content=content, sort_order=order * 10))
