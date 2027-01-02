"""SRM (procurement) API router: suppliers, purchase requests, contracts, orders, invoices."""

import logging
import os
import uuid
from datetime import datetime
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.permissions import (
    RECEIPT_STATUSES,
    can_write_receipt,
    has_permission,
    redact_finance,
    require_permission,
)
from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.gamification.service import GamificationService
from app.modules.projects.models import Project
from app.modules.srm.models import (
    Contract,
    Customer,
    Invoice,
    InvoiceItem,
    IssueItem,
    IssueRequest,
    PurchaseOrder,
    PurchaseRequest,
    ReturnItem,
    ReturnRequest,
    StockArrival,
    StockMove,
    Supplier,
    WarehouseItem,
)
from app.modules.srm.schemas import (
    ContractCreate,
    ContractResponse,
    ContractUpdate,
    CustomerCreate,
    CustomerResponse,
    CustomerUpdate,
    InvoiceCreate,
    InvoiceResponse,
    InvoiceUpdate,
    IssueRequestCreate,
    IssueRequestResponse,
    IssueRequestReturns,
    IssueRequestTransition,
    IssueRequestUpdate,
    IssueReturnSummary,
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    PurchaseOrderUpdate,
    PurchaseRequestCreate,
    PurchaseRequestResponse,
    PurchaseRequestUpdate,
    ReturnRequestCreate,
    ReturnRequestResponse,
    StockAdjust,
    StockArrivalResponse,
    StockAvailability,
    StockMoveResponse,
    StockReceipt,
    SupplierCreate,
    SupplierResponse,
    SupplierUpdate,
    WarehouseItemCreate,
    WarehouseItemResponse,
    WarehouseItemUpdate,
)

router = APIRouter(tags=["srm"])


async def _get_or_404(db: AsyncSession, model, obj_id: int, detail: str):
    result = await db.execute(select(model).where(model.id == obj_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail=detail)
    return obj


def _apply_update(obj, data) -> None:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, field, value)


# ---------- Suppliers ----------


@router.get("/suppliers", response_model=list[SupplierResponse])
async def list_suppliers(
    status: Optional[str] = None,
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Supplier)
    if status:
        query = query.where(Supplier.status == status)
    if category:
        query = query.where(Supplier.category == category)
    result = await db.execute(query.order_by(Supplier.name))
    return result.scalars().all()


@router.get("/suppliers/{supplier_id}", response_model=SupplierResponse)
async def get_supplier(
    supplier_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await _get_or_404(db, Supplier, supplier_id, "Supplier not found")


@router.post(
    "/suppliers", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED
)
async def create_supplier(
    data: SupplierCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.directories.write")),
):
    supplier = Supplier(**data.model_dump())
    db.add(supplier)
    await db.commit()
    await db.refresh(supplier)
    return supplier


@router.patch("/suppliers/{supplier_id}", response_model=SupplierResponse)
async def update_supplier(
    supplier_id: int,
    data: SupplierUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.directories.write")),
):
    supplier = await _get_or_404(db, Supplier, supplier_id, "Supplier not found")
    _apply_update(supplier, data)
    await db.commit()
    await db.refresh(supplier)
    return supplier


@router.delete("/suppliers/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_supplier(
    supplier_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.directories.write")),
):
    supplier = await _get_or_404(db, Supplier, supplier_id, "Supplier not found")
    await db.delete(supplier)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Customers ----------


@router.get("/customers", response_model=list[CustomerResponse])
async def list_customers(
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Customer)
    if status:
        query = query.where(Customer.status == status)
    result = await db.execute(query.order_by(Customer.name))
    return result.scalars().all()


@router.get("/customers/{customer_id}", response_model=CustomerResponse)
async def get_customer(
    customer_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await _get_or_404(db, Customer, customer_id, "Customer not found")


@router.post(
    "/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED
)
async def create_customer(
    data: CustomerCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.directories.write")),
):
    customer = Customer(**data.model_dump())
    db.add(customer)
    await db.commit()
    await db.refresh(customer)
    return customer


@router.patch("/customers/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: int,
    data: CustomerUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.directories.write")),
):
    customer = await _get_or_404(db, Customer, customer_id, "Customer not found")
    _apply_update(customer, data)
    await db.commit()
    await db.refresh(customer)
    return customer


@router.delete("/customers/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(
    customer_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.directories.write")),
):
    customer = await _get_or_404(db, Customer, customer_id, "Customer not found")
    await db.delete(customer)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Purchase requests ----------


@router.get("/purchase-requests", response_model=list[PurchaseRequestResponse])
async def list_purchase_requests(
    status: Optional[str] = None,
    project_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(PurchaseRequest)
    if status:
        query = query.where(PurchaseRequest.status == status)
    if project_id is not None:
        query = query.where(PurchaseRequest.project_id == project_id)
    result = await db.execute(query.order_by(PurchaseRequest.created_at.desc()))
    return redact_finance(result.scalars().all(), PurchaseRequestResponse, current_user)


@router.get("/purchase-requests/{request_id}", response_model=PurchaseRequestResponse)
async def get_purchase_request(
    request_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    item = await _get_or_404(
        db, PurchaseRequest, request_id, "Purchase request not found"
    )
    return redact_finance(item, PurchaseRequestResponse, current_user)


@router.post(
    "/purchase-requests",
    response_model=PurchaseRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_purchase_request(
    data: PurchaseRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.requests.write")),
):
    purchase_request = PurchaseRequest(**data.model_dump())
    db.add(purchase_request)
    await db.commit()
    await db.refresh(purchase_request)
    return purchase_request


@router.patch("/purchase-requests/{request_id}", response_model=PurchaseRequestResponse)
async def update_purchase_request(
    request_id: int,
    data: PurchaseRequestUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.requests.write")),
):
    purchase_request = await _get_or_404(
        db, PurchaseRequest, request_id, "Purchase request not found"
    )
    _apply_update(purchase_request, data)
    await db.commit()
    await db.refresh(purchase_request)
    return purchase_request


@router.delete(
    "/purchase-requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_purchase_request(
    request_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.requests.write")),
):
    purchase_request = await _get_or_404(
        db, PurchaseRequest, request_id, "Purchase request not found"
    )
    await db.delete(purchase_request)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Contracts ----------

# Договоры: только просматриваемые форматы — PDF и Word (редактируемый формат)
_ALLOWED_CONTRACT_ATTACHMENT_EXT = {".pdf", ".doc", ".docx"}


def _contract_attachments_dir() -> str:
    path = os.path.join(settings.IRIS_STORAGE_ROOT, "contract_attachments")
    os.makedirs(path, exist_ok=True)
    return path


@router.post("/contracts/attachments", status_code=status.HTTP_201_CREATED)
async def upload_contract_attachment(
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("srm.contracts.write")),
):
    """Загрузить файл договора до создания договора.

    Возвращает {file_name, stored_name}; пара передаётся при создании договора
    в полях attachment_name / attachment_stored.
    """
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in _ALLOWED_CONTRACT_ATTACHMENT_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"Недопустимый тип файла {ext!r}. Разрешены: {sorted(_ALLOWED_CONTRACT_ATTACHMENT_EXT)}",
        )
    stored_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(_contract_attachments_dir(), stored_name)
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    return {"file_name": file.filename, "stored_name": stored_name}


@router.get("/contracts/attachments/{stored_name}")
async def download_contract_attachment(
    stored_name: str,
    current_user: User = Depends(get_current_active_user),
):
    """Скачать прикреплённый файл договора."""
    if (
        not stored_name
        or "/" in stored_name
        or "\\" in stored_name
        or ".." in stored_name
    ):
        raise HTTPException(status_code=400, detail="Некорректное имя файла")
    file_path = os.path.join(_contract_attachments_dir(), stored_name)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Файл не найден")
    return FileResponse(file_path, filename=stored_name)


@router.get("/contracts", response_model=list[ContractResponse])
async def list_contracts(
    status: Optional[str] = None,
    supplier_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Contract)
    if status:
        query = query.where(Contract.status == status)
    if supplier_id is not None:
        query = query.where(Contract.supplier_id == supplier_id)
    result = await db.execute(query.order_by(Contract.created_at.desc()))
    return redact_finance(result.scalars().all(), ContractResponse, current_user)


@router.get("/contracts/{contract_id}", response_model=ContractResponse)
async def get_contract(
    contract_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    item = await _get_or_404(db, Contract, contract_id, "Contract not found")
    return redact_finance(item, ContractResponse, current_user)


@router.post(
    "/contracts", response_model=ContractResponse, status_code=status.HTTP_201_CREATED
)
async def create_contract(
    data: ContractCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.contracts.write")),
):
    contract = Contract(**data.model_dump())
    db.add(contract)
    await db.commit()
    await db.refresh(contract)
    return contract


@router.patch("/contracts/{contract_id}", response_model=ContractResponse)
async def update_contract(
    contract_id: int,
    data: ContractUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.contracts.write")),
):
    contract = await _get_or_404(db, Contract, contract_id, "Contract not found")
    _apply_update(contract, data)
    await db.commit()
    await db.refresh(contract)
    return contract


@router.delete("/contracts/{contract_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contract(
    contract_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.contracts.write")),
):
    contract = await _get_or_404(db, Contract, contract_id, "Contract not found")
    await db.delete(contract)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Purchase orders ----------


@router.get("/orders", response_model=list[PurchaseOrderResponse])
async def list_orders(
    status: Optional[str] = None,
    contract_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(PurchaseOrder)
    if status:
        query = query.where(PurchaseOrder.status == status)
    if contract_id is not None:
        query = query.where(PurchaseOrder.contract_id == contract_id)
    result = await db.execute(query.order_by(PurchaseOrder.created_at.desc()))
    return redact_finance(result.scalars().all(), PurchaseOrderResponse, current_user)


@router.get("/orders/{order_id}", response_model=PurchaseOrderResponse)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    item = await _get_or_404(db, PurchaseOrder, order_id, "Order not found")
    return redact_finance(item, PurchaseOrderResponse, current_user)


@router.post(
    "/orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED
)
async def create_order(
    data: PurchaseOrderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.orders.write")),
):
    order = PurchaseOrder(**data.model_dump())
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return order


# Допустимые переходы статусов заказа поставщику (зеркало UI-маршрута Orders.tsx)
ORDER_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"submitted", "cancelled"},
    "submitted": {"confirmed", "rejected", "cancelled"},
    "confirmed": {"in_production", "cancelled"},
    "in_production": {"shipped"},
    "shipped": {"in_transit", "delivered"},
    "in_transit": {"customs", "delivered"},
    "customs": {"delivered"},
    "delivered": {"inspection", "accepted", "rejected"},
    "inspection": {"accepted", "rejected"},
    "accepted": {"completed"},
    "rejected": {"draft", "cancelled"},
    "completed": set(),
}


@router.patch("/orders/{order_id}", response_model=PurchaseOrderResponse)
async def update_order(
    order_id: int,
    data: PurchaseOrderUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    # Write-guard (этап 3): МТО/Логистика правят заказ целиком (srm.orders.write);
    # кладовщик (srm.receipt.write) — только статусы приёмки, остальные поля нельзя.
    update_fields = {
        key
        for key, value in data.model_dump(exclude_unset=True).items()
        if value is not None
    }
    if not can_write_receipt(current_user, update_fields):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для изменения заказа",
        )
    if not has_permission(current_user, "srm.orders.write"):
        new_status = data.status.value if hasattr(data.status, "value") else data.status
        if new_status is not None and new_status not in RECEIPT_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Кладовщик может переводить заказ только в статусы приёмки: {sorted(RECEIPT_STATUSES)}",
            )
    order = await _get_or_404(db, PurchaseOrder, order_id, "Order not found")
    new_status = data.status.value if hasattr(data.status, "value") else data.status
    if new_status is not None and new_status != order.status:
        allowed = ORDER_TRANSITIONS.get(order.status, set())
        if new_status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Недопустимый переход статуса заказа: "
                    f"«{order.status}» → «{new_status}»"
                ),
            )
    _apply_update(order, data)
    await db.commit()
    await db.refresh(order)
    return order


@router.delete("/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.orders.write")),
):
    order = await _get_or_404(db, PurchaseOrder, order_id, "Order not found")
    await db.delete(order)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _redact_invoice_items(invoice, current_user: User) -> None:
    """Цены позиций скрываем вместе с суммой счёта (роли без finance.read)."""
    if has_permission(current_user, "finance.read"):
        return
    for item in getattr(invoice, "items", []):
        item.price = None


# ---------- Invoices ----------


@router.get("/invoices", response_model=list[InvoiceResponse])
async def list_invoices(
    status: Optional[str] = None,
    contract_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Invoice).options(selectinload(Invoice.items))
    if status:
        query = query.where(Invoice.status == status)
    if contract_id is not None:
        query = query.where(Invoice.contract_id == contract_id)
    result = await db.execute(query.order_by(Invoice.created_at.desc()))
    invoices = result.scalars().all()
    for invoice in invoices:
        _redact_invoice_items(invoice, current_user)
    return redact_finance(invoices, InvoiceResponse, current_user)


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(selectinload(Invoice.items))
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Invoice not found")
    _redact_invoice_items(item, current_user)
    return redact_finance(item, InvoiceResponse, current_user)


@router.post(
    "/invoices", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED
)
async def create_invoice(
    data: InvoiceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.invoices.write")),
):
    payload = data.model_dump(exclude={"items"})
    invoice = Invoice(**payload)
    invoice.items = [InvoiceItem(**item.model_dump()) for item in data.items]
    db.add(invoice)
    await db.commit()
    result = await db.execute(
        select(Invoice)
        .where(Invoice.id == invoice.id)
        .options(selectinload(Invoice.items))
    )
    invoice = result.scalar_one()
    await _ensure_arrivals(db, invoice)
    await db.commit()
    _redact_invoice_items(invoice, current_user)
    return invoice


@router.patch("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def update_invoice(
    invoice_id: int,
    data: InvoiceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.invoices.write")),
):
    invoice = await _get_or_404(db, Invoice, invoice_id, "Invoice not found")
    prev_status = invoice.status
    _apply_update(invoice, data)
    await db.commit()
    result = await db.execute(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(selectinload(Invoice.items))
    )
    invoice = result.scalar_one()
    if invoice.status == "paid" and prev_status != "paid":
        await _ensure_arrivals(db, invoice)
        await db.commit()
        # Геймификация: баллы за оплату счёта (МТО/логистика)
        try:
            await GamificationService(db).award_event(
                user_id=current_user.id,
                event_type="invoice_paid",
                points=10,
                xp=10,
                comment=f"Оплачен счёт #{getattr(invoice, 'number', None) or invoice_id}",
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Gamification award failed for invoice %s: %s", invoice_id, exc
            )
    _redact_invoice_items(invoice, current_user)
    return redact_finance(invoice, InvoiceResponse, current_user)


@router.delete("/invoices/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_invoice(
    invoice_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.invoices.write")),
):
    invoice = await _get_or_404(db, Invoice, invoice_id, "Invoice not found")
    await db.delete(invoice)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Issue requests (выдача оборудования: ПТО -> кладовщик -> монтажники -> списание) ----------

logger = logging.getLogger(__name__)


async def _notify_storekeepers_arrival(
    db: AsyncSession, invoice: Invoice, count: int
) -> None:
    """Кладовщики узнают, что по оплаченному счёту едет оборудование."""
    try:
        from app.modules.gamification.repository import NotificationRepository

        repo = NotificationRepository(db)
        result = await db.execute(
            select(User).where(User.role == "storekeeper", User.is_active.is_(True))
        )
        project = invoice.project_name or "без проекта"
        for user in result.scalars().all():
            await repo.create(
                user_id=user.id,
                type="stock_arrival",
                title=f"Ожидается приход по счёту {invoice.number}",
                message=(
                    f"Счёт {invoice.number} оплачен — к получению {count} поз. "
                    f"(проект: {project})"
                ),
                meta={"link": "/mto?tab=arrivals"},
            )
    except Exception as exc:  # noqa: BLE001 — уведомления не должны ломать API
        logger.warning("Failed to notify storekeepers about arrival: %s", exc)


async def _ensure_arrivals(db: AsyncSession, invoice: Invoice) -> None:
    """Оплаченный счёт -> позиции прихода, который ждёт кладовщик.

    Идемпотентно: повторный вызов для того же счёта ничего не создаёт.
    """
    if invoice.status != "paid":
        return
    result = await db.execute(
        select(func.count(StockArrival.id)).where(StockArrival.invoice_id == invoice.id)
    )
    if result.scalar():
        return
    items = list(getattr(invoice, "items", []) or [])
    if not items:
        return
    for idx, it in enumerate(items):
        db.add(
            StockArrival(
                invoice_id=invoice.id,
                invoice_number=invoice.number,
                position=idx,
                item_name=it.name,
                article=it.article,
                quantity=float(it.quantity),
                unit=it.unit,
                project_id=invoice.project_id,
                project_name=invoice.project_name,
            )
        )
    await _notify_storekeepers_arrival(db, invoice, len(items))


# Целевой статус -> (допустимые исходные статусы, требуемое право, текст для уведомления)
ISSUE_TRANSITIONS = {
    "picking": ({"submitted"}, "srm.receipt.write", "взята в комплектацию"),
    "issued": ({"picking"}, "srm.receipt.write", "выдана монтажникам"),
    "accepted": ({"issued"}, "srm.issues.installer", "принято в работу монтажником"),
    # Отдельная стадия упаковки: после приёмки монтажником оборудование
    # упаковывается и становится готовым к отгрузке.
    "packed": ({"accepted"}, "srm.receipt.write", "упакована и готова к отгрузке"),
    "shipped": ({"packed"}, "srm.receipt.write", "отгружена"),
    "written_off": ({"shipped"}, "srm.receipt.write", "списана"),
    "cancelled": ({"submitted", "picking"}, "srm.issues.pto", "отменена"),
}


def _can_read_issues(user: User) -> bool:
    return (
        has_permission(user, "srm.issues.pto")
        or has_permission(user, "srm.receipt.write")
        or has_permission(user, "srm.issues.installer")
    )


def _is_full_issue_access(user: User) -> bool:
    """ПТО и кладовщик видят все заявки; монтажник — только свои."""
    return has_permission(user, "srm.issues.pto") or has_permission(
        user, "srm.receipt.write"
    )


async def _load_issue(db: AsyncSession, issue_id: int) -> IssueRequest:
    item = await db.get(IssueRequest, issue_id)
    if not item:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    return item


async def _notify_issue_users(
    db: AsyncSession,
    issue: IssueRequest,
    kind: str,
) -> None:
    """Уведомления по заявке: кладовщики при создании, автор/исполнитель при переходах."""
    try:
        from app.modules.gamification.repository import NotificationRepository

        repo = NotificationRepository(db)
        now_str = datetime.utcnow().strftime("%d.%m.%Y %H:%M")
        if kind == "created":
            result = await db.execute(
                select(User).where(User.role == "storekeeper", User.is_active.is_(True))
            )
            for user in result.scalars().all():
                await repo.create(
                    user_id=user.id,
                    type="issue_request",
                    title="Новая заявка на выдачу оборудования",
                    message=(
                        f"Заявка {issue.number} от {issue.created_by_name}: "
                        f"{len(issue.items)} поз. Ожидает комплектации."
                    ),
                    meta={
                        "link": "/mto?tab=issues",
                        "issue_id": issue.id,
                        "issue_number": issue.number,
                    },
                )
            return
        status_text = {
            "picking": "взята в комплектацию кладовщиком",
            "issued": "выдана монтажникам",
            "accepted": "принято в работу монтажником",
            "packed": "упакована и готова к отгрузке",
            "shipped": "отгружена",
            "written_off": "списана",
            "cancelled": "отменена",
        }.get(issue.status, issue.status)
        title = f"Заявка {issue.number}: {status_text}"
        message = f"Заявка {issue.number} {status_text}. ({now_str})"
        targets = {issue.created_by}
        if issue.assignee_id:
            targets.add(issue.assignee_id)
        link = "/mto?tab=issues" if kind == "storekeeper" else "/issues"
        for uid in targets:
            await repo.create(
                user_id=uid,
                type="issue_request",
                title=title,
                message=message,
                meta={
                    "link": link,
                    "issue_id": issue.id,
                    "issue_number": issue.number,
                },
            )
    except Exception as exc:  # noqa: BLE001 — уведомления не должны ломать API
        logger.warning("Failed to notify issue users: %s", exc)


@router.get("/issue-requests", response_model=list[IssueRequestResponse])
async def list_issue_requests(
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not _can_read_issues(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    query = select(IssueRequest).order_by(IssueRequest.created_at.desc())
    if status:
        query = query.where(IssueRequest.status == status)
    if not _is_full_issue_access(current_user):
        # Монтажник видит только заявки, где он исполнитель
        query = query.where(IssueRequest.assignee_id == current_user.id)
    result = await db.execute(query)
    return list(result.scalars().unique().all())


@router.get("/issue-requests/{issue_id}", response_model=IssueRequestResponse)
async def get_issue_request(
    issue_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not _can_read_issues(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    return await _load_issue(db, issue_id)


@router.get("/issue-requests/{issue_id}/returns", response_model=IssueRequestReturns)
async def get_issue_request_returns(
    issue_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """История «выдано -> возвращено» по проекту заявки.

    Позволяет кладовщику при повторной комплектации видеть, сколько
    оборудования по каждой позиции уже вернули на склад (принято
    или ожидает приёмки), и список самих возвратов по проекту.
    """
    if not _can_read_issues(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    issue = await _load_issue(db, issue_id)
    # Возвраты ищем по проекту заявки: основной путь — project_id,
    # запасной — совпадение снапшота имени (для старых возвратов)
    conditions = []
    if issue.project_id is not None:
        conditions.append(ReturnRequest.project_id == issue.project_id)
    if issue.project_name:
        conditions.append(ReturnRequest.project_name == issue.project_name)
    if not conditions:
        return IssueRequestReturns(
            totals=[
                IssueReturnSummary(
                    name=it.name, unit=it.unit, issued=float(it.quantity)
                )
                for it in issue.items
            ],
            returns=[],
        )
    result = await db.execute(
        select(ReturnRequest)
        .where(or_(*conditions), ReturnRequest.status != "cancelled")
        .order_by(ReturnRequest.created_at.desc())
    )
    returns = list(result.scalars().unique().all())

    # Агрегируем возвращённое по наименованию позиции
    accepted_by_name: dict[str, float] = {}
    pending_by_name: dict[str, float] = {}
    for ret in returns:
        bucket = accepted_by_name if ret.status == "accepted" else pending_by_name
        for it in ret.items:
            bucket[it.name] = bucket.get(it.name, 0.0) + float(it.quantity)

    totals = [
        IssueReturnSummary(
            name=it.name,
            unit=it.unit,
            issued=float(it.quantity),
            returned_accepted=accepted_by_name.get(it.name, 0.0),
            returned_pending=pending_by_name.get(it.name, 0.0),
        )
        for it in issue.items
    ]
    return IssueRequestReturns(totals=totals, returns=returns)


@router.post(
    "/issue-requests",
    response_model=IssueRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_issue_request(
    payload: IssueRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.issues.pto")),
):
    year = datetime.now().year
    count_result = await db.execute(select(func.count(IssueRequest.id)))
    seq = count_result.scalar_one() + 1
    assignee_name = None
    if payload.assignee_id:
        assignee = await db.get(User, payload.assignee_id)
        if not assignee:
            raise HTTPException(status_code=404, detail="Исполнитель не найден")
        assignee_name = assignee.full_name or assignee.username or "—"
    project_name = None
    if payload.project_id:
        project = await db.get(Project, payload.project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Проект не найден")
        project_name = project.name
    item = IssueRequest(
        number=f"ЗВ-{year}-{seq:04d}",
        project_id=payload.project_id,
        project_name=project_name,
        assignee_id=payload.assignee_id,
        assignee_name=assignee_name,
        comment=payload.comment,
        created_by=current_user.id,
        created_by_name=current_user.full_name or current_user.username or "—",
        status="submitted",
        items=[IssueItem(**it.model_dump()) for it in payload.items],
    )
    db.add(item)
    await db.commit()
    # Геймификация: ПТО получает баллы за формирование заявки на комплектацию
    await GamificationService(db).award_event(
        current_user.id,
        "issue_request_created",
        points=5,
        xp=5,
        comment=f"Создана заявка на выдачу {item.number}",
    )
    item = await _load_issue(db, item.id)
    await _notify_issue_users(db, item, kind="created")
    return item


@router.patch("/issue-requests/{issue_id}", response_model=IssueRequestResponse)
async def update_issue_request(
    issue_id: int,
    payload: IssueRequestUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.issues.pto")),
):
    issue = await _load_issue(db, issue_id)
    if issue.status != "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Редактировать можно только заявку в статусе «Подана»",
        )
    if payload.project_id is not None:
        project = await db.get(Project, payload.project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Проект не найден")
        issue.project_id = payload.project_id
        issue.project_name = project.name
    if "assignee_id" in payload.model_fields_set:
        issue.assignee_id = payload.assignee_id
        issue.assignee_name = None
        if payload.assignee_id:
            assignee = await db.get(User, payload.assignee_id)
            if not assignee:
                raise HTTPException(status_code=404, detail="Исполнитель не найден")
            issue.assignee_name = assignee.full_name or assignee.username or "—"
    if payload.comment is not None:
        issue.comment = payload.comment
    if payload.items is not None:
        issue.items = [IssueItem(**it.model_dump()) for it in payload.items]
    await db.commit()
    return await _load_issue(db, issue_id)


@router.post(
    "/issue-requests/{issue_id}/transition", response_model=IssueRequestResponse
)
async def transition_issue_request(
    issue_id: int,
    payload: IssueRequestTransition,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not _can_read_issues(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    rule = ISSUE_TRANSITIONS.get(payload.status)
    if not rule:
        raise HTTPException(status_code=400, detail="Недопустимый целевой статус")
    allowed_from, required_perm, _ = rule
    issue = await _load_issue(db, issue_id)
    if issue.status not in allowed_from:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Переход из статуса «{issue.status}» в «{payload.status}» невозможен",
        )
    if not has_permission(current_user, required_perm):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для этого перехода",
        )
    now = datetime.utcnow()
    if payload.status == "accepted":
        # Приёмку подтверждает только назначенный исполнитель (монтажник)
        is_admin = current_user.role == "admin"
        if not is_admin and issue.assignee_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Подтвердить приёмку может только назначенный монтажник",
            )
        issue.accepted_at = now
    elif payload.status == "issued":
        issue.issued_at = now
        # Автоматическое списание со склада: блокируем, если остатков не хватает
        actor = current_user.full_name or current_user.username or "—"
        shortages: list[str] = []
        for it in issue.items:
            need = float(it.quantity)
            result = await db.execute(
                select(WarehouseItem)
                .where(WarehouseItem.name == it.name)
                .with_for_update()
            )
            wh_items = list(result.scalars().all())
            if not wh_items:
                shortages.append(f"«{it.name}» — позиция не заведена на складе")
                continue
            total = sum(float(w.quantity) for w in wh_items)
            if total < need:
                shortages.append(
                    f"«{it.name}»: нужно {need:g}, на складе {total:g} {wh_items[0].unit}"
                )
                continue
            remaining = need
            for w in wh_items:
                if remaining <= 0:
                    break
                take = min(float(w.quantity), remaining)
                w.quantity = float(w.quantity) - take
                db.add(
                    StockMove(
                        item_id=w.id,
                        change=-take,
                        balance_after=float(w.quantity),
                        reason="issue",
                        request_id=issue.id,
                        request_number=issue.number,
                        created_by=actor,
                    )
                )
                remaining -= take
        if shortages:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Недостаточно остатков на складе: " + "; ".join(shortages),
            )
        # Кладовщик может прямо при выдаче назначить другого получателя
        if payload.assignee_id is not None:
            assignee = await db.get(User, payload.assignee_id)
            if not assignee:
                raise HTTPException(status_code=404, detail="Исполнитель не найден")
            issue.assignee_id = assignee.id
            issue.assignee_name = assignee.full_name or assignee.username or "—"
    elif payload.status == "shipped":
        issue.shipped_at = now
    elif payload.status == "written_off":
        issue.written_off_at = now
    issue.status = payload.status
    await db.commit()
    # Геймификация: баллы за складские операции (кладовщик/монтажник)
    gam = GamificationService(db)
    if payload.status == "picking":
        await gam.award_event(
            current_user.id,
            "issue_picking_started",
            points=10,
            xp=10,
            comment=f"Взята в комплектацию заявка {issue.number}",
        )
    elif payload.status == "issued":
        await gam.award_event(
            current_user.id,
            "issue_issued",
            points=15,
            xp=15,
            comment=f"Выдано оборудование по заявке {issue.number}",
        )
    elif payload.status == "accepted":
        await gam.award_event(
            issue.assignee_id or current_user.id,
            "issue_accepted",
            points=10,
            xp=10,
            comment=f"Принято в работу по заявке {issue.number}",
        )
    elif payload.status == "shipped":
        await gam.award_event(
            current_user.id,
            "issue_shipped",
            points=5,
            xp=5,
            comment=f"Отгружена заявка {issue.number}",
        )
    issue = await _load_issue(db, issue.id)
    await _notify_issue_users(
        db,
        issue,
        kind="storekeeper" if required_perm == "srm.receipt.write" else "pto",
    )
    return issue


# ---------- Warehouse (остатки склада) ----------


def _can_read_stock(user: User) -> bool:
    """Остатки видят кладовщик и ПТО (при подаче заявок)."""
    return has_permission(user, "srm.receipt.write") or has_permission(
        user, "srm.issues.pto"
    )


def _actor_name(user: User) -> str:
    return user.full_name or user.username or "—"


@router.get("/warehouse/items", response_model=list[WarehouseItemResponse])
async def list_warehouse_items(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not _can_read_stock(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    result = await db.execute(select(WarehouseItem).order_by(WarehouseItem.name))
    return list(result.scalars().all())


@router.post(
    "/warehouse/items",
    response_model=WarehouseItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_warehouse_item(
    payload: WarehouseItemCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.receipt.write")),
):
    result = await db.execute(
        select(WarehouseItem).where(
            WarehouseItem.name == payload.name, WarehouseItem.unit == payload.unit
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Позиция «{payload.name} ({payload.unit})» уже заведена на складе",
        )
    item = WarehouseItem(
        name=payload.name,
        article=payload.article,
        unit=payload.unit,
        quantity=payload.quantity,
    )
    db.add(item)
    await db.flush()
    if payload.quantity > 0:
        db.add(
            StockMove(
                item_id=item.id,
                change=payload.quantity,
                balance_after=payload.quantity,
                reason="create",
                comment="Начальный остаток",
                created_by=_actor_name(current_user),
            )
        )
    await db.commit()
    await db.refresh(item)
    return item


@router.patch("/warehouse/items/{item_id}", response_model=WarehouseItemResponse)
async def update_warehouse_item(
    item_id: int,
    payload: WarehouseItemUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.receipt.write")),
):
    item = await _get_or_404(db, WarehouseItem, item_id, "Позиция не найдена")
    if payload.name is not None:
        item.name = payload.name
    if "article" in payload.model_fields_set:
        item.article = payload.article
    if payload.unit is not None:
        item.unit = payload.unit
    await db.commit()
    await db.refresh(item)
    return item


@router.post("/warehouse/items/{item_id}/receipt", response_model=WarehouseItemResponse)
async def warehouse_receipt(
    item_id: int,
    payload: StockReceipt,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.receipt.write")),
):
    item = await _get_or_404(db, WarehouseItem, item_id, "Позиция не найдена")
    item.quantity = float(item.quantity) + payload.quantity
    db.add(
        StockMove(
            item_id=item.id,
            change=payload.quantity,
            balance_after=float(item.quantity),
            reason="receipt",
            comment=payload.comment,
            created_by=_actor_name(current_user),
        )
    )
    await db.commit()
    await db.refresh(item)
    return item


@router.post("/warehouse/items/{item_id}/adjust", response_model=WarehouseItemResponse)
async def warehouse_adjust(
    item_id: int,
    payload: StockAdjust,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.receipt.write")),
):
    """Корректировка остатка до фактического значения (инвентаризация)."""
    item = await _get_or_404(db, WarehouseItem, item_id, "Позиция не найдена")
    old = float(item.quantity)
    item.quantity = payload.quantity
    db.add(
        StockMove(
            item_id=item.id,
            change=payload.quantity - old,
            balance_after=payload.quantity,
            reason="adjust",
            comment=payload.comment,
            created_by=_actor_name(current_user),
        )
    )
    await db.commit()
    await db.refresh(item)
    return item


@router.get("/warehouse/moves", response_model=list[StockMoveResponse])
async def list_stock_moves(
    item_id: Optional[int] = None,
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not _can_read_stock(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    query = select(StockMove).order_by(StockMove.created_at.desc()).limit(limit)
    if item_id is not None:
        query = query.where(StockMove.item_id == item_id)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/warehouse/availability", response_model=list[StockAvailability])
async def stock_availability(
    names: list[str] = Query(default=[]),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Остатки по наименованиям позиций (для окна выдачи и формы заявки)."""
    if not _can_read_stock(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    result: list[StockAvailability] = []
    for name in names:
        rows = (
            (await db.execute(select(WarehouseItem).where(WarehouseItem.name == name)))
            .scalars()
            .all()
        )
        result.append(
            StockAvailability(
                name=name,
                unit=rows[0].unit if rows else None,
                quantity=sum(float(r.quantity) for r in rows),
                matches=len(rows),
            )
        )
    return result


# ---------- Arrivals (приход по оплаченным счетам: кладовщик принимает на склад) ----------


@router.get("/arrivals", response_model=list[StockArrivalResponse])
async def list_arrivals(
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Ожидаемые и принятые позиции прихода (ожидание — первыми)."""
    if not _can_read_stock(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    query = select(StockArrival)
    if status:
        query = query.where(StockArrival.status == status)
    query = query.order_by(StockArrival.status.asc(), StockArrival.created_at.desc())
    result = await db.execute(query)
    return list(result.scalars().all())


@router.post("/arrivals/{arrival_id}/receive", response_model=StockArrivalResponse)
async def receive_arrival(
    arrival_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.receipt.write")),
):
    """Кладовщик нажал «Приход»: позиция уходит на склад с привязкой к проекту."""
    arrival = await _get_or_404(
        db, StockArrival, arrival_id, "Позиция прихода не найдена"
    )
    if arrival.status == "received":
        return arrival
    arrival.status = "received"
    arrival.received_at = datetime.utcnow()

    result = await db.execute(
        select(WarehouseItem).where(
            WarehouseItem.name == arrival.item_name,
            WarehouseItem.unit == arrival.unit,
        )
    )
    item = result.scalar_one_or_none()
    if item:
        item.quantity = float(item.quantity) + float(arrival.quantity)
        if item.article is None and arrival.article:
            item.article = arrival.article
        if item.project_id is None and arrival.project_id:
            item.project_id = arrival.project_id
            item.project_name = arrival.project_name
    else:
        item = WarehouseItem(
            name=arrival.item_name,
            article=arrival.article,
            unit=arrival.unit,
            quantity=float(arrival.quantity),
            project_id=arrival.project_id,
            project_name=arrival.project_name,
        )
        db.add(item)
        await db.flush()
    db.add(
        StockMove(
            item_id=item.id,
            change=float(arrival.quantity),
            balance_after=float(item.quantity),
            reason="receipt",
            comment=f"Приход по счёту {arrival.invoice_number}",
            created_by=_actor_name(current_user),
        )
    )
    await db.commit()
    # Геймификация: баллы кладовщику за приёмку на склад
    await GamificationService(db).award_event(
        current_user.id,
        "stock_received",
        points=10,
        xp=10,
        comment=f"Приёмка на склад: {arrival.item_name} ({arrival.quantity:g} {arrival.unit})",
    )
    await db.refresh(arrival)
    return arrival


# ---------- Returns (возврат оборудования на склад: монтажник -> кладовщик) ----------

RETURN_STATUS_TEXT = {
    "submitted": "ожидает приёмки",
    "accepted": "принят на склад",
    "cancelled": "отменён",
}


def _can_read_returns(user: User) -> bool:
    return has_permission(user, "srm.returns.installer") or has_permission(
        user, "srm.receipt.write"
    )


async def _load_return(db: AsyncSession, return_id: int) -> ReturnRequest:
    result = await db.execute(
        select(ReturnRequest).where(ReturnRequest.id == return_id)
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Возврат не найден")
    return item


async def _notify_return_users(db: AsyncSession, ret: ReturnRequest, kind: str) -> None:
    """Уведомления по возврату: кладовщики при создании, монтажник при приёмке/отмене."""
    try:
        from app.modules.gamification.repository import NotificationRepository

        repo = NotificationRepository(db)
        now_str = datetime.utcnow().strftime("%d.%m.%Y %H:%M")
        if kind == "created":
            result = await db.execute(
                select(User).where(User.role == "storekeeper", User.is_active.is_(True))
            )
            for user in result.scalars().all():
                await repo.create(
                    user_id=user.id,
                    type="return_request",
                    title="Новый возврат оборудования на склад",
                    message=(
                        f"Возврат {ret.number} от {ret.installer_name}: "
                        f"{len(ret.items)} поз. Ожидает приёмки."
                    ),
                    meta={"link": "/mto?tab=returns"},
                )
            return
        status_text = RETURN_STATUS_TEXT.get(ret.status, ret.status)
        title = f"Возврат {ret.number}: {status_text}"
        message = (
            f"Возврат {ret.number} {status_text}"
            f"{' кладовщиком ' + (ret.accepted_by_name or '') if ret.status == 'accepted' else ''}. "
            f"({now_str})"
        )
        await repo.create(
            user_id=ret.installer_id,
            type="return_request",
            title=title,
            message=message,
            meta={"link": "/my-issues"},
        )
    except Exception as exc:  # noqa: BLE001 — уведомления не должны ломать API
        logger.warning("Failed to notify return users: %s", exc)


@router.get("/returns", response_model=list[ReturnRequestResponse])
async def list_return_requests(
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not _can_read_returns(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для этого раздела",
        )
    query = select(ReturnRequest).order_by(ReturnRequest.created_at.desc())
    if status:
        query = query.where(ReturnRequest.status == status)
    if not has_permission(current_user, "srm.receipt.write"):
        # Монтажник видит только свои возвраты
        query = query.where(ReturnRequest.installer_id == current_user.id)
    result = await db.execute(query)
    return list(result.scalars().unique().all())


class MyEquipmentItem(BaseModel):
    """Оборудование монтажника, принятое в работу (агрегат по заявкам)."""

    name: str
    unit: str
    quantity: float
    # Номера заявок, по которым выдано
    requests: list[str] = Field(default_factory=list)
    # Проект из последней заявки (снапшот имени)
    project_name: Optional[str] = None


@router.get("/returns/my-equipment", response_model=list[MyEquipmentItem])
async def my_equipment(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.returns.installer")),
):
    """Оборудование, выданное текущему монтажнику и принятое в работу.

    Агрегирует позиции заявок в статусах «Выдано монтажникам»/«Принято в работу»/
    «Отгружено» — это то, что физически у монтажника и что он может вернуть.
    """
    result = await db.execute(
        select(IssueRequest)
        .where(
            IssueRequest.assignee_id == current_user.id,
            IssueRequest.status.in_(["issued", "accepted", "packed", "shipped"]),
        )
        .order_by(IssueRequest.issued_at.desc())
    )
    requests = list(result.scalars().unique().all())
    aggregated: dict[tuple[str, str], MyEquipmentItem] = {}
    for req in requests:
        for it in req.items:
            key = (it.name, it.unit)
            entry = aggregated.get(key)
            if entry is None:
                entry = MyEquipmentItem(
                    name=it.name, unit=it.unit, quantity=0, requests=[]
                )
                aggregated[key] = entry
            entry.quantity = round(entry.quantity + float(it.quantity), 3)
            if req.number not in entry.requests:
                entry.requests.append(req.number)
            if entry.project_name is None and req.project_name:
                entry.project_name = req.project_name
    return sorted(aggregated.values(), key=lambda e: e.name.lower())


@router.post(
    "/returns",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_return_request(
    payload: ReturnRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.returns.installer")),
):
    year = datetime.now().year
    count_result = await db.execute(select(func.count(ReturnRequest.id)))
    seq = count_result.scalar_one() + 1
    project_id = payload.project_id
    project_name = payload.project_name
    if project_id is None and project_name:
        # Фронт передаёт только имя проекта (снапшот из заявки на выдачу) —
        # восстанавливаем привязку к справочнику для истории «выдано -> возвращено»
        result = await db.execute(select(Project).where(Project.name == project_name))
        project = result.scalar_one_or_none()
        if project:
            project_id = project.id
    elif project_id is not None and project_name is None:
        project = await db.get(Project, project_id)
        if project:
            project_name = project.name
    item = ReturnRequest(
        number=f"ВЗ-{year}-{seq:04d}",
        installer_id=current_user.id,
        installer_name=current_user.full_name or current_user.username or "—",
        status="submitted",
        kind=payload.kind,
        project_id=project_id,
        project_name=project_name,
        reason=payload.reason,
        items=[ReturnItem(**it.model_dump()) for it in payload.items],
    )
    db.add(item)
    await db.commit()
    # Геймификация: монтажник получает баллы за оформление возврата
    # (брак/излишек с указанием причины — возвращает оборудование на склад)
    await GamificationService(db).award_event(
        current_user.id,
        "return_submitted",
        points=10,
        xp=10,
        comment=f"Оформлен возврат {item.number}",
    )
    item = await _load_return(db, item.id)
    await _notify_return_users(db, item, kind="created")
    return item


@router.post("/returns/{return_id}/accept", response_model=ReturnRequestResponse)
async def accept_return_request(
    return_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.receipt.write")),
):
    """Кладовщик принимает возврат: остаток возвращается на склад."""
    item = await _load_return(db, return_id)
    if item.status != "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Принять можно только возврат в статусе «Ожидает приёмки»",
        )
    actor = _actor_name(current_user)
    now = datetime.utcnow()
    for it in item.items:
        qty = float(it.quantity)
        result = await db.execute(
            select(WarehouseItem).where(WarehouseItem.name == it.name).with_for_update()
        )
        wh_items = list(result.scalars().all())
        if wh_items:
            wh = wh_items[0]
            wh.quantity = float(wh.quantity) + qty
            db.add(
                StockMove(
                    item_id=wh.id,
                    change=qty,
                    balance_after=float(wh.quantity),
                    reason="return",
                    request_number=item.number,
                    comment="Возврат от монтажника",
                    created_by=actor,
                )
            )
        else:
            # Позиции не было на складе — заводим автоматически
            wh = WarehouseItem(name=it.name, unit=it.unit, quantity=qty)
            db.add(wh)
            await db.flush()
            db.add(
                StockMove(
                    item_id=wh.id,
                    change=qty,
                    balance_after=qty,
                    reason="return",
                    request_number=item.number,
                    comment="Возврат от монтажника (позиция заведена автоматически)",
                    created_by=actor,
                )
            )
    item.status = "accepted"
    item.accepted_at = now
    item.accepted_by_name = actor
    await db.commit()
    # Геймификация: баллы кладовщику за приём возврата на склад
    await GamificationService(db).award_event(
        current_user.id,
        "return_accepted",
        points=10,
        xp=10,
        comment=f"Принят возврат {item.number}",
    )
    item = await _load_return(db, item.id)
    await _notify_return_users(db, item, kind="accepted")
    return item


@router.post("/returns/{return_id}/cancel", response_model=ReturnRequestResponse)
async def cancel_return_request(
    return_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("srm.returns.installer")),
):
    """Монтажник отменяет свой возврат, пока его не приняли."""
    item = await _load_return(db, return_id)
    if item.status != "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Отменить можно только возврат в статусе «Ожидает приёмки»",
        )
    if item.installer_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Отменить можно только свой возврат",
        )
    item.status = "cancelled"
    await db.commit()
    item = await _load_return(db, item.id)
    await _notify_return_users(db, item, kind="cancelled")
    return item
