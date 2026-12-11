import csv
import io
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_user, require_admin
from ...core.ratelimit import RateLimit
from ...models import User
from . import schemas, service
from .models import Expense, Product, Project, Sale

router = APIRouter(prefix="/income")
BANGLADESH = timezone(timedelta(hours=6))


def find(db: Session, model, ident: int, what: str, lock: bool = False):
    query = select(model).where(model.id == ident)
    if lock:
        query = query.with_for_update()
    item = db.scalar(query)
    if item is None:
        raise HTTPException(404, f"{what} not found")
    return item


def open_project(db: Session, project_id: int, lock: bool = False) -> Project:
    project = find(db, Project, project_id, "Project", lock)
    if project.status == "closed":
        raise HTTPException(400, "This project is closed. Reopen it to record more sales or expenses.")
    return project


# ================= Projects =================
@router.get("/projects", response_model=list[schemas.ProjectOut], tags=["Income projects"])
def list_projects(status: str = "", kind: str = "", _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every member can see what each project earns. Details of each sale and expense are for admins."""
    query = select(Project).order_by(Project.status, Project.name)
    if status:
        query = query.where(Project.status == status)
    if kind:
        query = query.where(Project.kind == kind)
    known = service.all_project_totals(db)
    return [service.project_out(p, known) for p in db.scalars(query)]


@router.get("/projects/{project_id}", response_model=schemas.ProjectOut, tags=["Income projects"])
def get_project(project_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.project_out(find(db, Project, project_id, "Project"), service.all_project_totals(db))


@router.post("/projects", response_model=schemas.ProjectOut, status_code=201, tags=["Income projects"])
def create_project(data: schemas.ProjectIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    project = Project(**data.model_dump(), created_by=admin.id)
    db.add(project)
    db.commit()
    return service.project_out(project, {})


@router.put("/projects/{project_id}", response_model=schemas.ProjectOut, tags=["Income projects"])
def update_project(project_id: int, data: schemas.ProjectIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    project = find(db, Project, project_id, "Project")
    for key, value in data.model_dump().items():
        setattr(project, key, value)
    db.commit()
    return service.project_out(project, service.all_project_totals(db))


@router.delete("/projects/{project_id}", status_code=204, tags=["Income projects"])
def delete_project(project_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    project = find(db, Project, project_id, "Project")
    if db.scalar(select(Sale.id).where(Sale.project_id == project_id).limit(1)) or \
            db.scalar(select(Expense.id).where(Expense.project_id == project_id).limit(1)):
        raise HTTPException(409, "This project has sales or expenses, so it cannot be deleted. Close it instead.")
    db.delete(project)
    db.commit()


# ================= Products =================
@router.get("/projects/{project_id}/products", response_model=list[schemas.ProductOut], tags=["Products"])
def list_products(project_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    find(db, Project, project_id, "Project")
    return [service.product_out(p) for p in db.scalars(select(Product).where(Product.project_id == project_id).order_by(Product.name))]


@router.post("/projects/{project_id}/products", response_model=schemas.ProductOut, status_code=201, tags=["Products"])
def create_product(project_id: int, data: schemas.ProductIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    find(db, Project, project_id, "Project")
    product = Product(project_id=project_id, **data.model_dump())
    db.add(product)
    db.commit()
    return service.product_out(product)


@router.put("/products/{product_id}", response_model=schemas.ProductOut, tags=["Products"])
def update_product(product_id: int, data: schemas.ProductIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    product = find(db, Product, product_id, "Product", lock=True)
    for key, value in data.model_dump().items():
        setattr(product, key, value)
    db.commit()
    return service.product_out(product)


@router.delete("/products/{product_id}", status_code=204, tags=["Products"])
def delete_product(product_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    product = find(db, Product, product_id, "Product")
    if db.scalar(select(Sale.id).where(Sale.product_id == product_id).limit(1)):
        raise HTTPException(409, "This product has sales, so it cannot be deleted. Hide it instead.")
    db.delete(product)
    db.commit()


# ================= Sales =================
@router.get("/projects/{project_id}/sales", response_model=list[schemas.SaleOut], tags=["Sales"])
def list_sales(project_id: int, status: str = "", date_from: date | None = None, date_to: date | None = None,
               _: User = Depends(require_admin), db: Session = Depends(get_db)):
    find(db, Project, project_id, "Project")
    query = select(Sale).where(Sale.project_id == project_id).order_by(Sale.sale_date.desc(), Sale.id.desc()).limit(500)
    if status:
        query = query.where(Sale.status == status)
    return list(db.scalars(service.in_period(query, Sale.sale_date, date_from, date_to)))


@router.post("/projects/{project_id}/sales", response_model=schemas.SaleOut, status_code=201, tags=["Sales"],
             dependencies=[Depends(RateLimit(120, 600))])
def record_sale(project_id: int, data: schemas.SaleIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    open_project(db, project_id)
    product = None
    if data.product_id is not None:
        product = find(db, Product, data.product_id, "Product", lock=True)  # locked, so stock cannot go below zero
        if product.project_id != project_id or not product.is_active:
            raise HTTPException(404, "Product not found in this project")
        if product.stock is not None:
            if data.quantity > product.stock:
                raise HTTPException(409, f"Only {product.stock} of {product.name} in stock")
            product.stock -= data.quantity
    price = data.unit_price or product.unit_price
    sale = Sale(project_id=project_id, product_id=product.id if product else None,
                item_name=(product.name if product else data.item_name), quantity=data.quantity, unit_price=price,
                total=(Decimal(price) * data.quantity).quantize(Decimal("0.01")), sale_date=data.sale_date,
                customer_name=data.customer_name, payment_method=data.payment_method, note=data.note, recorded_by=admin.id)
    db.add(sale)
    db.commit()
    return sale


@router.post("/sales/{sale_id}/void", response_model=schemas.SaleOut, tags=["Sales"])
def void_sale(sale_id: int, data: schemas.VoidIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Sales are never edited or deleted. A wrong one is voided with a reason, and the stock goes back."""
    sale = find(db, Sale, sale_id, "Sale", lock=True)
    if sale.status != "valid":
        raise HTTPException(409, "This sale is already voided")
    if sale.product_id:
        product = find(db, Product, sale.product_id, "Product", lock=True)
        if product.stock is not None:
            product.stock += sale.quantity
    sale.status, sale.void_reason, sale.voided_at = "voided", data.reason, datetime.now(timezone.utc)
    db.commit()
    return sale


# ================= Expenses =================
@router.get("/projects/{project_id}/expenses", response_model=list[schemas.ExpenseOut], tags=["Expenses"])
def list_expenses(project_id: int, status: str = "", category: str = "", date_from: date | None = None, date_to: date | None = None,
                  _: User = Depends(require_admin), db: Session = Depends(get_db)):
    find(db, Project, project_id, "Project")
    query = select(Expense).where(Expense.project_id == project_id).order_by(Expense.expense_date.desc(), Expense.id.desc()).limit(500)
    if status:
        query = query.where(Expense.status == status)
    if category:
        query = query.where(Expense.category == category)
    return list(db.scalars(service.in_period(query, Expense.expense_date, date_from, date_to)))


@router.post("/projects/{project_id}/expenses", response_model=schemas.ExpenseOut, status_code=201, tags=["Expenses"],
             dependencies=[Depends(RateLimit(120, 600))])
def record_expense(project_id: int, data: schemas.ExpenseIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    open_project(db, project_id)
    expense = Expense(project_id=project_id, recorded_by=admin.id, **data.model_dump())
    db.add(expense)
    db.commit()
    return expense


@router.post("/expenses/{expense_id}/void", response_model=schemas.ExpenseOut, tags=["Expenses"])
def void_expense(expense_id: int, data: schemas.VoidIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    expense = find(db, Expense, expense_id, "Expense", lock=True)
    if expense.status != "valid":
        raise HTTPException(409, "This expense is already voided")
    expense.status, expense.void_reason, expense.voided_at = "voided", data.reason, datetime.now(timezone.utc)
    db.commit()
    return expense


# ================= Reports =================
@router.get("/report", response_model=schemas.Report, tags=["Income reports"])
def report(project_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
           _: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Revenue, expenses and profit for one project, or for all of them when project_id is left out."""
    if project_id:
        find(db, Project, project_id, "Project")
    return service.report(db, project_id, date_from, date_to)


@router.get("/export/{what}.csv", tags=["Income reports"])
def export(what: str, project_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
           _: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Sales or expenses as a CSV file that opens in Excel or Google Sheets."""
    if what not in ("sales", "expenses"):
        raise HTTPException(404, "Choose sales or expenses")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    names = dict(db.execute(select(Project.id, Project.name)).all())
    if what == "sales":
        query = select(Sale).order_by(Sale.sale_date, Sale.id).limit(10000)
        if project_id:
            query = query.where(Sale.project_id == project_id)
        writer.writerow(["Date", "Project", "Item", "Quantity", "Unit price (Tk)", "Total (Tk)", "Customer", "Payment", "Note", "Status", "Void reason"])
        for s in db.scalars(service.in_period(query, Sale.sale_date, date_from, date_to)):
            writer.writerow([s.sale_date, service.csv_safe(names.get(s.project_id)), service.csv_safe(s.item_name), s.quantity, s.unit_price,
                             s.total, service.csv_safe(s.customer_name), s.payment_method, service.csv_safe(s.note), s.status,
                             service.csv_safe(s.void_reason)])
    else:
        query = select(Expense).order_by(Expense.expense_date, Expense.id).limit(10000)
        if project_id:
            query = query.where(Expense.project_id == project_id)
        writer.writerow(["Date", "Project", "Category", "Description", "Amount (Tk)", "Status", "Void reason"])
        for e in db.scalars(service.in_period(query, Expense.expense_date, date_from, date_to)):
            writer.writerow([e.expense_date, service.csv_safe(names.get(e.project_id)), e.category, service.csv_safe(e.description), e.amount,
                             e.status, service.csv_safe(e.void_reason)])
    body = "\ufeff" + buffer.getvalue()  # the BOM lets Excel show Bengali text correctly
    return StreamingResponse(iter([body]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{what}.csv"'})
