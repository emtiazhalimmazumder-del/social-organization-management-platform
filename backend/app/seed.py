"""Creates the admin account (and optional sample data).

    python -m app.seed          # admin account only
    python -m app.seed --demo   # admin account + sample members and feature data
"""
import sys

from sqlalchemy import select

from .core.config import settings
from .core.database import SessionLocal
from .core.features import load_features
from .core.security import hash_password
from .models import User

DEMO_PASSWORD = "demo12345"
DEMO_USERS = [
    # name, e-mail, phone, district, volunteer
    ("Rahim Uddin", "rahim@example.com", "01711111111", "Dhaka", True),
    ("Karima Begum", "karima@example.com", "01722222222", "Dhaka", True),
    ("Sajid Hasan", "sajid@example.com", "01733333333", "Chattogram", True),
    ("Nusrat Jahan", "nusrat@example.com", "01744444444", "Dhaka", False),
    ("Tanvir Alam", "tanvir@example.com", "01755555555", "Sylhet", False),
]


def add_user(db, name, email, phone, district, password, **extra) -> None:
    if not db.scalar(select(User).where(User.email == email)):
        db.add(User(name=name, email=email, phone=phone, district=district,
                    password_hash=hash_password(password), **extra))


def main() -> None:
    if len(settings.admin_password) < 8:
        sys.exit("Set ADMIN_PASSWORD (at least 8 characters) in the .env file first.")
    with SessionLocal() as db:
        add_user(db, "Administrator", settings.admin_email.lower(), "01700000000", "Dhaka",
                 settings.admin_password, role="admin")
        db.commit()
        print(f"Admin account ready: {settings.admin_email}")
        if "--demo" in sys.argv:
            for name, email, phone, district, volunteer in DEMO_USERS:
                add_user(db, name, email, phone, district, DEMO_PASSWORD, is_volunteer=volunteer)
            db.commit()
            for feature in load_features():
                feature.seed(db)
                db.commit()
            print(f"Demo data added. Demo members use the password: {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
