"""SRM (procurement) models: suppliers, purchase requests, contracts, orders, invoices."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Supplier(Base):
    __tablename__ = "srm_suppliers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    inn: Mapped[str] = mapped_column(String(20))
    kpp: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    ogrn: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    type: Mapped[str] = mapped_column(
        String(50)
    )  # manufacturer, distributor, contractor, service_provider, customer
    category: Mapped[str] = mapped_column(
        String(50)
    )  # materials, equipment, services, subcontractors, supply
    status: Mapped[str] = mapped_column(
        String(50), default="draft"
    )  # draft, verification, approved, active, suspended, blacklisted, archived
    rating: Mapped[float] = mapped_column(default=0.0)
    contact_name: Mapped[str] = mapped_column(String(255))
    contact_email: Mapped[str] = mapped_column(String(255))
    contact_phone: Mapped[str] = mapped_column(String(50))
    address: Mapped[str] = mapped_column(String(500))
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verified_by_legal: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by_accountant: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        Index("ix_srm_suppliers_category", "category"),
        Index("ix_srm_suppliers_status", "status"),
    )


class Customer(Base):
    """Заказчик (контрагент по договорам). Отдельное хранилище от поставщиков."""

    __tablename__ = "srm_customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    inn: Mapped[str] = mapped_column(String(20))
    kpp: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    ogrn: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    type: Mapped[str] = mapped_column(
        String(50)
    )  # manufacturer, distributor, contractor, service_provider, customer
    category: Mapped[str] = mapped_column(
        String(50)
    )  # materials, equipment, services, subcontractors, supply
    status: Mapped[str] = mapped_column(
        String(50), default="draft"
    )  # draft, verification, approved, active, suspended, blacklisted, archived
    rating: Mapped[float] = mapped_column(default=0.0)
    contact_name: Mapped[str] = mapped_column(String(255))
    contact_email: Mapped[str] = mapped_column(String(255))
    contact_phone: Mapped[str] = mapped_column(String(50))
    address: Mapped[str] = mapped_column(String(500))
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verified_by_legal: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by_accountant: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (Index("ix_srm_customers_status", "status"),)


class PurchaseRequest(Base):
    __tablename__ = "srm_purchase_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    project_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        String(50), default="draft"
    )  # draft, submitted, manager_review, director_review, approved, rejected, rfq_sent, quotation_received, comparison, po_issued, completed
    requester: Mapped[str] = mapped_column(String(255))
    amount: Mapped[float] = mapped_column(Numeric(15, 2))
    currency: Mapped[str] = mapped_column(String(3), default="RUB")
    priority: Mapped[str] = mapped_column(
        String(20), default="medium"
    )  # low, medium, high, critical
    deadline: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        Index("ix_srm_purchase_requests_project_id", "project_id"),
        Index("ix_srm_purchase_requests_status", "status"),
    )


class Contract(Base):
    __tablename__ = "srm_contracts"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(255))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("srm_customers.id"))  # заказчик
    supplier_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        String(50), default="draft"
    )  # draft, legal_review, negotiation, approved, signed, active, completed, terminated
    amount: Mapped[float] = mapped_column(Numeric(15, 2))
    margin_pct: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="RUB")
    start_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    end_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    project_name: Mapped[str] = mapped_column(String(255))
    # Прикреплённый файл договора (скан/PDF)
    attachment_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    attachment_stored: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        Index("ix_srm_contracts_supplier_id", "supplier_id"),
        Index("ix_srm_contracts_status", "status"),
    )


class PurchaseOrder(Base):
    __tablename__ = "srm_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(100))
    contract_id: Mapped[int] = mapped_column(ForeignKey("srm_contracts.id"))
    supplier_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        String(50), default="draft"
    )  # draft, submitted, confirmed, in_production, shipped, in_transit, customs, delivered, inspection, accepted, rejected, completed
    amount: Mapped[float] = mapped_column(Numeric(15, 2))
    currency: Mapped[str] = mapped_column(String(3), default="RUB")
    order_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivery_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    project_name: Mapped[str] = mapped_column(String(255))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        Index("ix_srm_orders_contract_id", "contract_id"),
        Index("ix_srm_orders_status", "status"),
    )


class Invoice(Base):
    __tablename__ = "srm_invoices"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(100))
    supplier_name: Mapped[str] = mapped_column(String(255))
    contract_id: Mapped[int] = mapped_column(ForeignKey("srm_contracts.id"))
    order_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("srm_orders.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(50), default="draft"
    )  # draft, on_approval, to_pay, paid + legacy: received, verified, approved, overdue, cancelled
    amount: Mapped[float] = mapped_column(Numeric(15, 2))
    currency: Mapped[str] = mapped_column(String(3), default="RUB")
    issue_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    due_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    paid_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Проект (заказан по выигранному тендеру; снапшот имени — в project_name).
    # FK намеренно нет: проект выбирается из выигранных тендеров, а не из справочника проектов.
    project_id: Mapped[Optional[int]] = mapped_column(nullable=True)
    project_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        Index("ix_srm_invoices_contract_id", "contract_id"),
        Index("ix_srm_invoices_status", "status"),
    )

    items: Mapped[list["InvoiceItem"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="InvoiceItem.position",
    )


class InvoiceItem(Base):
    """Позиция счёта поставщика (забивает МТО при регистрации счёта)."""

    __tablename__ = "srm_invoice_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("srm_invoices.id", ondelete="CASCADE")
    )
    position: Mapped[int] = mapped_column(default=0)
    name: Mapped[str] = mapped_column(String(255))
    article: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    quantity: Mapped[float] = mapped_column(default=1)
    unit: Mapped[str] = mapped_column(String(20), default="шт")
    price: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True)

    invoice: Mapped["Invoice"] = relationship(back_populates="items")

    __table_args__ = (
        Index("ix_srm_invoice_items_invoice_id", "invoice_id"),
    )


class IssueRequest(Base):
    """Заявка на выдачу оборудования (ПТО -> кладовщик -> монтажники -> списание)."""

    __tablename__ = "srm_issue_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(50))  # ЗВ-2026-0001
    # Привязка к справочнику проектов (снапшот имени — в project_name)
    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("projects.id"), nullable=True
    )
    project_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Монтажник/бригада, которой выдают оборудование
    assignee_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    assignee_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), default="submitted"
    )  # submitted, picking, issued, accepted, shipped, written_off, cancelled
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_by_name: Mapped[str] = mapped_column(String(255))
    issued_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    accepted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )  # дата приёмки монтажником («Принято в работу»)
    shipped_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    written_off_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (Index("ix_srm_issue_requests_status", "status"),)

    items: Mapped[list["IssueItem"]] = relationship(
        "IssueItem", cascade="all, delete-orphan", lazy="selectin"
    )


class IssueItem(Base):
    """Позиция заявки на выдачу: наименование оборудования и количество."""

    __tablename__ = "srm_issue_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("srm_issue_requests.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(500))
    quantity: Mapped[float] = mapped_column(Numeric(15, 3))
    unit: Mapped[str] = mapped_column(String(20), default="шт.")

    __table_args__ = (Index("ix_srm_issue_items_request_id", "request_id"),)


class WarehouseItem(Base):
    """Остаток оборудования/материалов на складе (одна складская позиция)."""

    __tablename__ = "srm_warehouse_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(500))
    article: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    unit: Mapped[str] = mapped_column(String(20), default="шт.")
    quantity: Mapped[float] = mapped_column(Numeric(15, 3), default=0)
    # Проект, под который заведён остаток (при приходе по счёту с проектом)
    project_id: Mapped[Optional[int]] = mapped_column(nullable=True)
    project_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (UniqueConstraint("name", "unit", name="uq_warehouse_item"),)


class StockMove(Base):
    """Движение по складу: приход, списание на выдачу, корректировка."""

    __tablename__ = "srm_stock_moves"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("srm_warehouse_items.id", ondelete="CASCADE")
    )
    change: Mapped[float] = mapped_column(Numeric(15, 3))  # +приход / -списание
    balance_after: Mapped[float] = mapped_column(Numeric(15, 3))
    reason: Mapped[str] = mapped_column(
        String(50)
    )  # create, receipt, issue, adjust
    request_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("srm_issue_requests.id", ondelete="SET NULL"), nullable=True
    )
    request_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )

    __table_args__ = (Index("ix_srm_stock_moves_item_id", "item_id"),)


class StockArrival(Base):
    """Приход по оплаченному счёту: позиции, которые кладовщик ждёт от поставщика.

    Создаётся автоматически при переводе счёта в статус «Оплачен».
    Кладовщик нажимает «Приход» — позиция уходит на склад (остаток растёт)
    и сохраняет привязку к проекту, под который заказывалась.
    """

    __tablename__ = "srm_stock_arrivals"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("srm_invoices.id", ondelete="CASCADE")
    )
    invoice_number: Mapped[str] = mapped_column(String(100))
    position: Mapped[int] = mapped_column(default=0)
    item_name: Mapped[str] = mapped_column(String(500))
    article: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(15, 3))
    unit: Mapped[str] = mapped_column(String(20), default="шт.")
    project_id: Mapped[Optional[int]] = mapped_column(nullable=True)
    project_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default="expected"
    )  # expected, received
    received_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )

    __table_args__ = (
        Index("ix_srm_stock_arrivals_invoice_id", "invoice_id"),
        Index("ix_srm_stock_arrivals_status", "status"),
    )


class ReturnRequest(Base):
    """Возврат оборудования на склад (монтажник -> кладовщик).

    Оформляется при браке, пересорте или возврате неизрасходованных
    остатков. Кладовщик подтверждает приём — остаток возвращается на склад.
    """

    __tablename__ = "srm_return_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(50))  # ВЗ-2026-0001
    # Монтажник/бригада, которая возвращает оборудование
    installer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    installer_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        String(50), default="submitted"
    )  # submitted, accepted, cancelled
    # Тип возврата: defect (брак) / excess (излишек, неизрасходованный остаток)
    kind: Mapped[str] = mapped_column(String(20), default="excess")
    # Проект из заявки на выдачу (для истории «выдано -> возвращено» у ПТО)
    project_id: Mapped[Optional[int]] = mapped_column(nullable=True)
    project_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # брак, остаток, ...
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    accepted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    accepted_by_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (Index("ix_srm_return_requests_status", "status"),)

    items: Mapped[list["ReturnItem"]] = relationship(
        "ReturnItem", cascade="all, delete-orphan", lazy="selectin"
    )


class ReturnItem(Base):
    """Позиция возврата: наименование оборудования и количество."""

    __tablename__ = "srm_return_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    return_id: Mapped[int] = mapped_column(
        ForeignKey("srm_return_requests.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(500))
    quantity: Mapped[float] = mapped_column(Numeric(15, 3))
    unit: Mapped[str] = mapped_column(String(20), default="шт.")
