"""SRM Pydantic schemas (mirror frontend types in src/types/srm.ts)."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

SupplierStatus = Literal[
    "draft",
    "verification",
    "approved",
    "active",
    "suspended",
    "blacklisted",
    "archived",
]
SupplierType = Literal[
    "manufacturer", "distributor", "contractor", "service_provider", "customer"
]
SupplierCategory = Literal[
    "materials", "equipment", "services", "subcontractors", "supply"
]
PurchaseRequestStatus = Literal[
    "draft",
    "submitted",
    "manager_review",
    "director_review",
    "approved",
    "rejected",
    "rfq_sent",
    "quotation_received",
    "comparison",
    "po_issued",
    "completed",
]
RequestPriority = Literal["low", "medium", "high", "critical"]
ContractStatus = Literal[
    "draft",
    "legal_review",
    "negotiation",
    "approved",
    "signed",
    "active",
    "completed",
    "terminated",
]
OrderStatus = Literal[
    "draft",
    "submitted",
    "confirmed",
    "in_production",
    "shipped",
    "in_transit",
    "customs",
    "delivered",
    "inspection",
    "accepted",
    "rejected",
    "completed",
]
InvoiceStatus = Literal[
    "draft",
    "on_approval",
    "to_pay",
    "paid",
    # legacy-статусы (старые данные)
    "received",
    "verified",
    "approved",
    "overdue",
    "cancelled",
]


# ---------- Supplier ----------


class SupplierBase(BaseModel):
    """Shared supplier fields."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(..., min_length=1, max_length=255)
    inn: str = Field(..., min_length=1, max_length=20)
    kpp: Optional[str] = Field(None, max_length=20)
    ogrn: Optional[str] = Field(None, max_length=20)
    type: SupplierType
    category: SupplierCategory
    status: SupplierStatus = "draft"
    rating: float = Field(0.0, ge=0, le=5)
    contact_name: str = Field(..., max_length=255)
    contact_email: str = Field(..., max_length=255)
    contact_phone: str = Field(..., max_length=50)
    address: str = Field(..., max_length=500)
    website: Optional[str] = Field(None, max_length=255)
    verified_by_legal: bool = False
    verified_by_accountant: bool = False


class SupplierCreate(SupplierBase):
    """Schema for creating a supplier."""


class SupplierUpdate(BaseModel):
    """Schema for updating supplier fields (all optional)."""

    model_config = ConfigDict(from_attributes=True)

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    inn: Optional[str] = Field(None, min_length=1, max_length=20)
    kpp: Optional[str] = Field(None, max_length=20)
    ogrn: Optional[str] = Field(None, max_length=20)
    type: Optional[SupplierType] = None
    category: Optional[SupplierCategory] = None
    status: Optional[SupplierStatus] = None
    rating: Optional[float] = Field(None, ge=0, le=5)
    contact_name: Optional[str] = Field(None, max_length=255)
    contact_email: Optional[str] = Field(None, max_length=255)
    contact_phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=500)
    website: Optional[str] = Field(None, max_length=255)
    verified_by_legal: Optional[bool] = None
    verified_by_accountant: Optional[bool] = None


class SupplierResponse(SupplierBase):
    """Supplier response schema."""

    id: int
    created_at: datetime
    updated_at: datetime


# ---------- Customer ----------
# Заказчики — отдельное хранилище, поля совпадают с поставщиками.


class CustomerCreate(SupplierBase):
    """Schema for creating a customer."""


class CustomerUpdate(SupplierUpdate):
    """Schema for updating customer fields (all optional)."""


class CustomerResponse(SupplierResponse):
    """Customer response schema."""


# ---------- PurchaseRequest ----------


class PurchaseRequestBase(BaseModel):
    """Shared purchase request fields."""

    model_config = ConfigDict(from_attributes=True)

    number: str = Field("", max_length=100)
    title: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    project_id: int
    project_name: str = Field(..., max_length=255)
    status: PurchaseRequestStatus = "draft"
    requester: str = Field(..., max_length=255)
    amount: float = Field(..., ge=0)
    currency: str = Field("RUB", min_length=3, max_length=3)
    priority: RequestPriority = "medium"
    deadline: Optional[datetime] = None


class PurchaseRequestCreate(PurchaseRequestBase):
    """Schema for creating a purchase request."""


class PurchaseRequestUpdate(BaseModel):
    """Schema for updating purchase request fields (all optional)."""

    model_config = ConfigDict(from_attributes=True)

    number: Optional[str] = Field(None, max_length=100)
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = Field(None, max_length=255)
    status: Optional[PurchaseRequestStatus] = None
    requester: Optional[str] = Field(None, max_length=255)
    amount: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    priority: Optional[RequestPriority] = None
    deadline: Optional[datetime] = None


class PurchaseRequestResponse(PurchaseRequestBase):
    """Purchase request response schema."""

    id: int
    created_at: datetime
    # Скрывается (None) для ролей без finance.read
    amount: Optional[float] = None


# ---------- Contract ----------


class ContractBase(BaseModel):
    """Shared contract fields."""

    model_config = ConfigDict(from_attributes=True)

    number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=255)
    supplier_id: int
    supplier_name: str = Field(..., max_length=255)
    status: ContractStatus = "draft"
    amount: float = Field(..., ge=0)
    margin_pct: Optional[float] = Field(None, ge=0, le=100)
    currency: str = Field("RUB", min_length=3, max_length=3)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    project_id: int
    project_name: str = Field(..., max_length=255)
    attachment_name: Optional[str] = Field(None, max_length=255)
    attachment_stored: Optional[str] = Field(None, max_length=255)


class ContractCreate(ContractBase):
    """Schema for creating a contract."""


class ContractUpdate(BaseModel):
    """Schema for updating contract fields (all optional)."""

    model_config = ConfigDict(from_attributes=True)

    number: Optional[str] = Field(None, min_length=1, max_length=100)
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = Field(None, max_length=255)
    status: Optional[ContractStatus] = None
    amount: Optional[float] = Field(None, ge=0)
    margin_pct: Optional[float] = Field(None, ge=0, le=100)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = Field(None, max_length=255)
    attachment_name: Optional[str] = Field(None, max_length=255)
    attachment_stored: Optional[str] = Field(None, max_length=255)


class ContractResponse(ContractBase):
    """Contract response schema."""

    id: int
    # Скрывается (None) для ролей без finance.read
    amount: Optional[float] = None


# ---------- PurchaseOrder ----------


class PurchaseOrderBase(BaseModel):
    """Shared purchase order fields."""

    model_config = ConfigDict(from_attributes=True)

    number: str = Field(..., min_length=1, max_length=100)
    contract_id: int
    supplier_name: str = Field(..., max_length=255)
    status: OrderStatus = "draft"
    amount: float = Field(..., ge=0)
    currency: str = Field("RUB", min_length=3, max_length=3)
    order_date: Optional[datetime] = None
    delivery_date: Optional[datetime] = None
    project_id: int
    project_name: str = Field(..., max_length=255)


class PurchaseOrderCreate(PurchaseOrderBase):
    """Schema for creating a purchase order."""


class PurchaseOrderUpdate(BaseModel):
    """Schema for updating purchase order fields (all optional)."""

    model_config = ConfigDict(from_attributes=True)

    number: Optional[str] = Field(None, min_length=1, max_length=100)
    contract_id: Optional[int] = None
    supplier_name: Optional[str] = Field(None, max_length=255)
    status: Optional[OrderStatus] = None
    amount: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    order_date: Optional[datetime] = None
    delivery_date: Optional[datetime] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = Field(None, max_length=255)


class PurchaseOrderResponse(PurchaseOrderBase):
    """Purchase order response schema."""

    id: int
    # Скрывается (None) для ролей без finance.read
    amount: Optional[float] = None


# ---------- Invoice ----------


class InvoiceItemBase(BaseModel):
    """Позиция счёта (забивает МТО при регистрации)."""

    model_config = ConfigDict(from_attributes=True)

    position: int = 0
    name: str = Field(..., min_length=1, max_length=255)
    article: Optional[str] = Field(None, max_length=100)
    quantity: float = Field(1, gt=0)
    unit: str = Field("шт", max_length=20)
    # Скрывается (None) для ролей без finance.read
    price: Optional[float] = Field(None, ge=0)


class InvoiceItemCreate(InvoiceItemBase):
    """Schema for creating invoice item."""


class InvoiceItemResponse(InvoiceItemBase):
    """Invoice item response schema."""

    id: int
    invoice_id: int


class InvoiceBase(BaseModel):
    """Shared invoice fields."""

    model_config = ConfigDict(from_attributes=True)

    number: str = Field(..., min_length=1, max_length=100)
    supplier_name: str = Field(..., max_length=255)
    contract_id: int
    order_id: Optional[int] = None
    status: InvoiceStatus = "draft"
    amount: float = Field(..., ge=0)
    currency: str = Field("RUB", min_length=3, max_length=3)
    issue_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    paid_date: Optional[datetime] = None
    # Проект из выигранных тендеров (под который заказан материал)
    project_id: Optional[int] = None
    project_name: Optional[str] = Field(None, max_length=255)


class InvoiceCreate(InvoiceBase):
    """Schema for creating an invoice."""

    items: list[InvoiceItemCreate] = []


class InvoiceUpdate(BaseModel):
    """Schema for updating invoice fields (all optional)."""

    model_config = ConfigDict(from_attributes=True)

    number: Optional[str] = Field(None, min_length=1, max_length=100)
    supplier_name: Optional[str] = Field(None, max_length=255)
    contract_id: Optional[int] = None
    order_id: Optional[int] = None
    status: Optional[InvoiceStatus] = None
    amount: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    issue_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    paid_date: Optional[datetime] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = Field(None, max_length=255)


class InvoiceResponse(InvoiceBase):
    """Invoice response schema."""

    id: int
    # Скрывается (None) для ролей без finance.read
    amount: Optional[float] = None
    items: list[InvoiceItemResponse] = []


# ---------- StockArrival (приход по оплаченному счёту) ----------


class StockArrivalResponse(BaseModel):
    """Позиция прихода: ожидается от поставщика / принята на склад."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_id: int
    invoice_number: str
    position: int
    item_name: str
    article: Optional[str] = None
    quantity: float
    unit: str
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    status: str  # expected, received
    received_at: Optional[datetime] = None
    created_at: datetime


# ---------- IssueRequest (выдача оборудования) ----------

IssueRequestStatus = Literal[
    "submitted",
    "picking",
    "issued",
    "accepted",
    "packed",
    "shipped",
    "written_off",
    "cancelled",
]


class IssueItemBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str = Field(..., min_length=1, max_length=500)
    quantity: float = Field(..., gt=0)
    unit: str = Field("шт.", min_length=1, max_length=20)


class IssueItemCreate(IssueItemBase):
    pass


class IssueItemResponse(IssueItemBase):
    id: int
    request_id: int


class IssueRequestBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    project_id: Optional[int] = None  # ссылка на справочник проектов
    assignee_id: Optional[int] = None
    comment: Optional[str] = None


class IssueRequestCreate(IssueRequestBase):
    items: list[IssueItemCreate] = Field(default_factory=list)


class IssueRequestUpdate(BaseModel):
    """Редактирование заявки ПТО (только в статусе submitted)."""

    project_id: Optional[int] = None
    assignee_id: Optional[int] = None
    comment: Optional[str] = None
    items: Optional[list[IssueItemCreate]] = None


class IssueRequestResponse(IssueRequestBase):
    id: int
    number: str
    project_name: Optional[str] = None  # снапшот имени проекта на момент заявки
    assignee_name: Optional[str] = None
    status: IssueRequestStatus
    created_by: int
    created_by_name: str
    issued_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    shipped_at: Optional[datetime] = None
    written_off_at: Optional[datetime] = None
    created_at: datetime
    items: list[IssueItemResponse] = Field(default_factory=list)


class IssueRequestTransition(BaseModel):
    status: IssueRequestStatus
    # Кладовщик при выдаче может сменить получателя (монтажника)
    # без запроса новой заявки от ПТО
    assignee_id: Optional[int] = None


# ---------- История возвратов по заявке (выдано -> возвращено) ----------


class IssueReturnSummary(BaseModel):
    """Итог по позиции заявки: сколько выдано и сколько возвращено по проекту."""

    name: str
    unit: Optional[str] = None
    issued: float  # количество в заявке на выдачу
    returned_accepted: float = 0  # принято на склад по проекту
    returned_pending: float = 0  # ожидает приёмки кладовщиком


# ---------- Warehouse (склад) ----------

STOCK_MOVE_REASON = Literal["create", "receipt", "issue", "adjust", "return"]


class WarehouseItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    article: Optional[str] = Field(None, max_length=100)
    unit: str = Field("шт.", min_length=1, max_length=20)
    quantity: float = Field(0, ge=0)


class WarehouseItemUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=500)
    article: Optional[str] = Field(None, max_length=100)
    unit: Optional[str] = Field(None, min_length=1, max_length=20)


class WarehouseItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    article: Optional[str] = None
    unit: str
    quantity: float
    # Проект, под который заведён остаток (при приходе по счёту с проектом)
    project_id: Optional[int] = None
    project_name: Optional[str] = None


class StockReceipt(BaseModel):
    quantity: float = Field(..., gt=0)
    comment: Optional[str] = None


class StockAdjust(BaseModel):
    quantity: float = Field(..., ge=0)
    comment: Optional[str] = None


class StockMoveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    change: float
    balance_after: float
    reason: STOCK_MOVE_REASON
    request_id: Optional[int] = None
    request_number: Optional[str] = None
    comment: Optional[str] = None
    created_by: str
    created_at: datetime


class StockAvailability(BaseModel):
    """Остаток склада для позиции заявки (по наименованию)."""

    name: str
    unit: Optional[str] = None
    quantity: float
    matches: int  # сколько складских позиций совпало по наименованию


# ---------- Returns (возврат оборудования на склад) ----------

ReturnStatus = Literal["submitted", "accepted", "cancelled"]


class ReturnItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    quantity: float = Field(..., gt=0)
    unit: str = Field("шт.", min_length=1, max_length=20)


class ReturnItemResponse(ReturnItemCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    return_id: int


ReturnKind = Literal["defect", "excess"]


class ReturnRequestCreate(BaseModel):
    """Монтажник оформляет возврат: брак, пересорт, неизрасходованный остаток."""

    items: list[ReturnItemCreate] = Field(..., min_length=1)
    kind: ReturnKind = "excess"
    reason: Optional[str] = Field(None, max_length=1000)
    # Проект из заявки на выдачу (для истории «выдано -> возвращено» у ПТО)
    project_id: Optional[int] = None
    project_name: Optional[str] = Field(None, max_length=255)


class ReturnRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    installer_id: int
    installer_name: str
    status: ReturnStatus
    kind: ReturnKind = "excess"
    reason: Optional[str] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    accepted_at: Optional[datetime] = None
    accepted_by_name: Optional[str] = None
    created_at: datetime
    items: list[ReturnItemResponse] = Field(default_factory=list)


class IssueRequestReturns(BaseModel):
    """История возвратов по проекту заявки: итоги по позициям + список возвратов."""

    totals: list[IssueReturnSummary] = Field(default_factory=list)
    returns: list[ReturnRequestResponse] = Field(default_factory=list)
