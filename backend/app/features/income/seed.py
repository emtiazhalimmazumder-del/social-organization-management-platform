"""Sample projects, sales and expenses, for demonstrations. Replace them with real data."""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from .models import Expense, Product, Project, Sale

PROJECTS = [
    # name, kind, description, days since start
    ("Handmade jute bags (sample)", "handicraft", "Women in the community make jute bags and sell them at fairs and online.", 120),
    ("Embroidery and tailoring course (sample)", "skill_program", "A three-month paid course for young women, with a small fee that covers the trainer.", 90),
    ("Clay pottery and decor (sample)", "handicraft", "Painted clay pots and decorations made by local artisans.", 60),
]
# project index -> products: name, price, stock (None = not tracked)
PRODUCTS = {
    0: [("Large jute shopping bag", 450, 40), ("Small jute pouch", 180, 60), ("Jute laptop sleeve", 650, 25)],
    1: [("Course fee (monthly)", 1500, None)],
    2: [("Painted clay pot", 350, 30), ("Clay wall decoration", 500, 20)],
}
# project index, product index, quantity, days ago, method, customer
SALES = [
    (0, 0, 6, 80, "cash", "Winter Fair stall"), (0, 1, 12, 75, "bkash", ""), (0, 0, 4, 50, "bkash", "Online order"),
    (0, 2, 3, 30, "cash", ""), (0, 1, 8, 12, "nagad", "Office bulk order"), (0, 0, 5, 4, "cash", "Local market"),
    (1, 0, 10, 60, "bank", "Batch 1 students"), (1, 0, 12, 30, "bank", "Batch 1 students"), (1, 0, 9, 3, "bkash", "Batch 1 students"),
    (2, 0, 7, 35, "cash", ""), (2, 1, 4, 20, "bkash", "Cafe order"), (2, 0, 6, 6, "cash", "Craft fair"),
]
# project index, category, description, amount, days ago
EXPENSES = [
    (0, "materials", "Jute fabric and thread", 9000, 85), (0, "wages", "Artisan payments, month 1", 6000, 60),
    (0, "transport", "Delivery to the winter fair", 800, 79), (0, "materials", "Zips and dyes", 3500, 33),
    (0, "wages", "Artisan payments, month 2", 6500, 20), (0, "marketing", "Facebook page promotion", 1200, 10),
    (1, "training", "Trainer fee, month 1", 6000, 58), (1, "equipment", "Two sewing machines (second hand)", 14000, 88),
    (1, "training", "Trainer fee, month 2", 6000, 28), (1, "materials", "Fabric for practice", 2500, 45),
    (2, "materials", "Clay and paint", 4200, 55), (2, "rent", "Kiln time", 1500, 34), (2, "transport", "Cafe delivery", 400, 19),
]


def seed(db: Session) -> None:
    if db.scalar(select(Project.id).limit(1)):
        return
    admin = db.scalar(select(User).where(User.role == "admin"))
    today = date.today()
    projects, products = [], {}
    for index, (name, kind, description, days) in enumerate(PROJECTS):
        project = Project(name=name, kind=kind, description=description, start_date=today - timedelta(days=days),
                          created_by=admin.id if admin else None)
        project.products = [Product(name=n, unit_price=price, stock=stock) for n, price, stock in PRODUCTS[index]]
        db.add(project)
        projects.append(project)
    db.flush()
    for project_index, product_index, quantity, days_ago, method, customer in SALES:
        project = projects[project_index]
        product = next(p for p in project.products if p.name == PRODUCTS[project_index][product_index][0])
        if product.stock is not None:
            product.stock -= quantity
        db.add(Sale(project_id=project.id, product_id=product.id, item_name=product.name, quantity=quantity, unit_price=product.unit_price,
                    total=Decimal(product.unit_price) * quantity, sale_date=today - timedelta(days=days_ago), customer_name=customer,
                    payment_method=method, recorded_by=admin.id if admin else None))
    for project_index, category, description, amount, days_ago in EXPENSES:
        db.add(Expense(project_id=projects[project_index].id, category=category, description=description, amount=amount,
                       expense_date=today - timedelta(days=days_ago), recorded_by=admin.id if admin else None))
