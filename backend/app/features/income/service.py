"""Money totals, reports and the shapes returned by the API. Voided sales and expenses are never counted."""
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Expense, Product, Project, Sale

ZERO = Decimal("0.00")


def csv_safe(value) -> str:
    """Stops spreadsheet programs from running a cell as a formula (for example one starting with =)."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def money(value) -> Decimal:
    return Decimal(value or 0).quantize(Decimal("0.01"))


def totals(revenue, expenses) -> dict:
    revenue, expenses = money(revenue), money(expenses)
    profit = revenue - expenses
    return {"revenue": revenue, "expenses": expenses, "profit": profit,
            "margin_percent": round(float(profit * 100 / revenue), 1) if revenue > 0 else None}


def in_period(query, column, date_from: date | None, date_to: date | None):
    if date_from:
        query = query.where(column >= date_from)
    if date_to:
        query = query.where(column <= date_to)
    return query


def project_totals(db: Session, project_id: int | None = None, date_from: date | None = None, date_to: date | None = None) -> dict:
    sales = select(func.coalesce(func.sum(Sale.total), 0), func.count(Sale.id)).where(Sale.status == "valid")
    costs = select(func.coalesce(func.sum(Expense.amount), 0), func.count(Expense.id)).where(Expense.status == "valid")
    if project_id:
        sales, costs = sales.where(Sale.project_id == project_id), costs.where(Expense.project_id == project_id)
    revenue, sales_count = db.execute(in_period(sales, Sale.sale_date, date_from, date_to)).one()
    spent, expense_count = db.execute(in_period(costs, Expense.expense_date, date_from, date_to)).one()
    return {**totals(revenue, spent), "sales_count": sales_count, "expense_count": expense_count}


def all_project_totals(db: Session) -> dict[int, tuple]:
    revenue = {pid: (total, n) for pid, total, n in db.execute(
        select(Sale.project_id, func.sum(Sale.total), func.count(Sale.id)).where(Sale.status == "valid").group_by(Sale.project_id))}
    spent = dict(db.execute(select(Expense.project_id, func.sum(Expense.amount)).where(Expense.status == "valid").group_by(Expense.project_id)).all())
    return {pid: (*revenue.get(pid, (0, 0)), spent.get(pid, 0)) for pid in set(revenue) | set(spent)}


def project_out(project: Project, known: dict[int, tuple]) -> dict:
    revenue, count, spent = known.get(project.id, (0, 0, 0))
    return {"id": project.id, "name": project.name, "kind": project.kind, "description": project.description,
            "status": project.status, "start_date": project.start_date, "sales_count": count, **totals(revenue, spent)}


def report(db: Session, project_id: int | None, date_from: date | None, date_to: date | None) -> dict:
    result = project_totals(db, project_id, date_from, date_to)

    def scoped(query, model, date_column):
        query = query.where(model.status == "valid")
        if project_id:
            query = query.where(model.project_id == project_id)
        return in_period(query, date_column, date_from, date_to)

    month_sales = func.to_char(Sale.sale_date, "YYYY-MM")
    month_costs = func.to_char(Expense.expense_date, "YYYY-MM")
    months: dict[str, list] = {}
    for month, total in db.execute(scoped(select(month_sales, func.sum(Sale.total)), Sale, Sale.sale_date).group_by(month_sales)):
        months.setdefault(month, [0, 0])[0] = total
    for month, total in db.execute(scoped(select(month_costs, func.sum(Expense.amount)), Expense, Expense.expense_date).group_by(month_costs)):
        months.setdefault(month, [0, 0])[1] = total
    result["by_month"] = [{"month": m, **totals(r, e)} for m, (r, e) in sorted(months.items())]
    result["expenses_by_category"] = [
        {"name": c, "amount": money(a)} for c, a in db.execute(
            scoped(select(Expense.category, func.sum(Expense.amount)), Expense, Expense.expense_date)
            .group_by(Expense.category).order_by(func.sum(Expense.amount).desc()))]
    result["top_items"] = [
        {"name": n, "amount": money(a), "quantity": int(q)} for n, a, q in db.execute(
            scoped(select(Sale.item_name, func.sum(Sale.total), func.sum(Sale.quantity)), Sale, Sale.sale_date)
            .group_by(Sale.item_name).order_by(func.sum(Sale.total).desc()).limit(8))]
    result["by_payment_method"] = [
        {"name": m, "amount": money(a)} for m, a in db.execute(
            scoped(select(Sale.payment_method, func.sum(Sale.total)), Sale, Sale.sale_date)
            .group_by(Sale.payment_method).order_by(func.sum(Sale.total).desc()))]
    return result


def product_out(product: Product) -> dict:
    return {"id": product.id, "name": product.name, "unit_price": product.unit_price, "stock": product.stock,
            "is_active": product.is_active}


def assistant_context(db: Session) -> list[str]:
    lines = []
    for p in db.scalars(select(Project).where(Project.status == "active").order_by(Project.name)):
        what = {"handicraft": "handicraft sales", "skill_program": "skill-development programme"}.get(p.kind, "project")
        lines.append(f"Income project '{p.name}' ({what}): {p.description[:150]}")
    lines.append("Income projects raise money for the organization's work. Members can see each project's profit on the Income Projects page.")
    return lines
