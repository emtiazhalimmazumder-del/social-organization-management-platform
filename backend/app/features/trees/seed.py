"""Sample campaigns and planted trees, for demonstrations. Replace them with real data.

The sample photos are simple pictures drawn here, so the demo works without any real photos.
"""
import io
import random
from datetime import date, timedelta

from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.uploads import save_image
from ...models import User
from .models import CampaignMember, PlantedTree, TreeCampaign, TreeCheck

CAMPAIGNS = [
    # title, description, location, target, days since start, days until end (None = no end)
    ("Green Dhaka 2026 (sample)", "Plant fruit and shade trees along school boundaries and community grounds in Dhaka.",
     "Dhaka North", 500, 70, 120),
    ("Riverbank Protection Drive (sample)", "Native trees whose roots hold the soil along eroding riverbanks.",
     "Sylhet and Sunamganj", 300, 40, None),
    ("Mangrove Restoration (sample)", "Seedlings planted with coastal communities to protect villages from storms.",
     "Khulna coast", 800, 200, -20),
]
# campaign index, member email, species, quantity, days ago, status
TREES = [
    (0, "nusrat@example.com", "Mango", 3, 55, "alive"), (0, "nusrat@example.com", "Neem", 5, 30, "alive"),
    (0, "tanvir@example.com", "Krishnachura", 4, 40, "needs_care"), (0, "karima@example.com", "Jackfruit", 2, 25, "alive"),
    (0, "tanvir@example.com", "Guava", 6, 10, "alive"), (1, "tanvir@example.com", "Arjun", 8, 20, "alive"),
    (1, "rahim@example.com", "Bamboo", 12, 15, "alive"), (1, "sajid@example.com", "Banyan", 1, 8, "dead"),
]
COLORS = [(46, 125, 50), (56, 142, 60), (27, 94, 32), (85, 139, 47)]


def sample_photo(seed_number: int) -> bytes:
    """A small drawing of a tree, different for every picture."""
    rng = random.Random(seed_number)
    image = Image.new("RGB", (480, 360), (200 + rng.randint(0, 40), 230, 245))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 280, 480, 360), fill=(110, 160, 80))
    trunk_x = 200 + rng.randint(-40, 80)
    draw.rectangle((trunk_x, 170, trunk_x + 28, 300), fill=(101, 67, 33))
    for _ in range(5):
        cx, cy, r = trunk_x + 14 + rng.randint(-45, 45), 130 + rng.randint(-30, 30), rng.randint(50, 80)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rng.choice(COLORS))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=80)
    return out.getvalue()


def seed(db: Session) -> None:
    if db.scalar(select(TreeCampaign.id).limit(1)):
        return
    admin = db.scalar(select(User).where(User.role == "admin"))
    today = date.today()
    campaigns = []
    for title, description, location, target, started, ends in CAMPAIGNS:
        campaign = TreeCampaign(title=title, description=description, location=location, target_trees=target,
                                start_date=today - timedelta(days=started), end_date=None if ends is None else today + timedelta(days=ends),
                                status="closed" if ends is not None and ends < 0 else "active", created_by=admin.id if admin else None)
        db.add(campaign)
        campaigns.append(campaign)
    db.flush()
    users = {u.email: u for u in db.scalars(select(User))}
    joined = set()
    for index, (campaign_index, email, species, quantity, days_ago, status) in enumerate(TREES):
        user, campaign = users.get(email), campaigns[campaign_index]
        if user is None:
            continue
        if (campaign.id, user.id) not in joined:
            joined.add((campaign.id, user.id))
            db.add(CampaignMember(campaign_id=campaign.id, user_id=user.id))
        tree = PlantedTree(campaign_id=campaign.id, user_id=user.id, user_name=user.name, species=species, quantity=quantity,
                           planted_on=today - timedelta(days=days_ago), latitude=23.78 + index * 0.01, longitude=90.40 + index * 0.01,
                           notes="Planted with the neighbourhood children." if index % 3 == 0 else "", status=status,
                           photo=save_image(sample_photo(index), "trees"))
        if status != "alive":
            note = "Leaves are turning yellow. Needs water." if status == "needs_care" else "The sapling did not survive the heavy rain."
            tree.checks.append(TreeCheck(user_id=user.id, status=status, note=note, photo=None))
        db.add(tree)
