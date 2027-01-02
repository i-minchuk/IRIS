"""Глобальный поиск по всей программе (единый поиск в шапке).

Поиск выполняется по всем объектам, к которым у пользователя есть доступ
(RBAC): проекты, документы, замечания, задачи, тендеры, закупки/МТО, архив,
пользователи (только администратор). Возвращает плоский список результатов
с видом объекта — фронтенд группирует и ранжирует их по разделам.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import has_permission
from app.db.session import get_db
from app.models.archive import ArchiveEntry
from app.modules.auth.deps import get_current_active_user, is_admin
from app.modules.auth.models import User
from app.modules.documents.models import Document
from app.modules.projects.models import Project
from app.modules.remarks.models import Remark
from app.modules.search.schemas import SearchItem, SearchResponse
from app.modules.srm.models import (
    Contract,
    Invoice,
    PurchaseOrder,
    PurchaseRequest,
    Supplier,
)
from app.modules.tasks.models import Task
from app.modules.tenders.models import Tender

router = APIRouter(tags=["Search"])


def _escape(value: str) -> str:
    """Экранирование спецсимволов LIKE."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _join(*parts: object, sep: str = " · ") -> str | None:
    text = sep.join(str(p).strip() for p in parts if p is not None and str(p).strip())
    return text or None


def _cut(value: str | None, limit: int = 120) -> str:
    if not value:
        return ""
    flat = " ".join(str(value).split())
    return flat if len(flat) <= limit else f"{flat[: limit - 1]}…"


_LABELS_RU = {
    "new": "Новый",
    "open": "Открыт",
    "in_progress": "В работе",
    "in_review": "На проверке",
    "on_review": "На согласовании",
    "on_approval": "На согласовании",
    "to_pay": "К оплате",
    "paid": "Оплачен",
    "pending": "Ожидает",
    "resolved": "Решён",
    "closed": "Закрыт",
    "draft": "Черновик",
    "approved": "Утверждён",
    "rejected": "Отклонён",
    "archived": "В архиве",
    "completed": "Выполнен",
    "done": "Выполнено",
    "cancelled": "Отменён",
    "canceled": "Отменён",
    "issued": "Выдан",
    "accepted": "Принят",
    "active": "Активен",
    "inactive": "Неактивен",
    "signed": "Подписан",
    "sent": "Отправлен",
    "delivered": "Доставлен",
    "in_transit": "В пути",
    "at_risk": "Под риском",
    "on_track": "В графике",
    "not_started": "Не начат",
    "in_stock": "На складе",
    "p1_critical": "Критический",
    "p2_major": "Высокий",
    "p3_minor": "Средний",
    "low": "Низкий",
    "medium": "Средний",
    "high": "Высокий",
    "critical": "Критический",
    "admin": "Администратор",
    "director": "Директор",
    "deputy_director": "Зам. директора",
    "department_head": "Начальник отдела",
    "gip": "ГИП",
    "doc_controller": "Технический документооборот",
    "engineer": "Инженер",
    "designer": "Проектировщик",
    "pto": "ПТО",
    "mto": "МТО",
    "logistics": "Логистика",
    "storekeeper": "Кладовщик",
    "installer": "Монтажник",
    "manager": "Менеджер",
    "site_manager": "Руководитель участка",
    "norm_controller": "Нормоконтролёр",
}


def _ru(value: object) -> str | None:
    """Человекочитаемая подпись статуса/роли (значение enum -> строка)."""
    if value is None:
        return None
    raw = getattr(value, "value", value)
    text = str(raw)
    return _LABELS_RU.get(text.lower(), text)


@router.get("", response_model=SearchResponse)
async def global_search(
    q: str = Query(..., min_length=2, max_length=120, description="Поисковый запрос"),
    limit: int = Query(5, ge=1, le=20, description="Максимум результатов на раздел"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> SearchResponse:
    """Поиск по всей программе по доступным пользователю разделам."""
    query = q.strip()
    if len(query) < 2:
        return SearchResponse(query=query, items=[])
    pattern = f"%{_escape(query)}%"
    items: list[SearchItem] = []

    async def add(kind: str, url: str, stmt, to_item) -> None:
        rows = (await db.execute(stmt.limit(limit))).scalars().all()
        for row in rows:
            title, subtitle = to_item(row)
            items.append(
                SearchItem(
                    kind=kind,
                    id=str(getattr(row, "id", "")),
                    title=_cut(title, 140) or _cut(query, 140),
                    subtitle=_cut(subtitle) or None,
                    url=url.format(id=getattr(row, "id", "")),
                )
            )

    if has_permission(current_user, "projects.read"):
        await add(
            "project",
            "/projects",
            select(Project)
            .where(
                or_(
                    Project.name.ilike(pattern, escape="\\"),
                    Project.code.ilike(pattern, escape="\\"),
                    Project.customer_name.ilike(pattern, escape="\\"),
                    Project.contract_number.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Project.id.desc()),
            lambda p: (
                p.name or p.code or "Проект",
                _join(p.code, p.customer_name, p.contract_number),
            ),
        )

    if has_permission(current_user, "documents.read"):
        await add(
            "document",
            "/documents/{id}",
            select(Document)
            .where(
                or_(
                    Document.name.ilike(pattern, escape="\\"),
                    Document.number.ilike(pattern, escape="\\"),
                    Document.doc_type.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Document.id.desc()),
            lambda d: (d.name or d.number or "Документ", _join(d.number, d.doc_type)),
        )

    if has_permission(current_user, "remarks.read"):
        await add(
            "remark",
            "/remarks",
            select(Remark)
            .where(
                or_(
                    Remark.title.ilike(pattern, escape="\\"),
                    Remark.description.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Remark.id.desc()),
            lambda r: (
                r.title or f"Замечание #{r.id}",
                _join(r.category, _ru(r.status)),
            ),
        )

    if has_permission(current_user, "tasks.read"):
        await add(
            "task",
            "/my-tasks",
            select(Task)
            .where(
                or_(
                    Task.title.ilike(pattern, escape="\\"),
                    Task.description.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Task.id.desc()),
            lambda t: (
                t.title or f"Задача #{t.id}",
                _join(_ru(t.status), _ru(t.priority)),
            ),
        )

    if has_permission(current_user, "tenders.read"):
        await add(
            "tender",
            "/portfolio?tab=tenders&tender={id}",
            select(Tender)
            .where(
                or_(
                    Tender.name.ilike(pattern, escape="\\"),
                    Tender.kp_number.ilike(pattern, escape="\\"),
                    Tender.customer_name.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Tender.id.desc()),
            lambda t: (
                t.name or t.kp_number or "Тендер",
                _join(t.kp_number, t.customer_name, _ru(t.stage)),
            ),
        )

    if has_permission(current_user, "srm.read"):
        await add(
            "purchase_request",
            "/srm/purchase-requests",
            select(PurchaseRequest)
            .where(
                or_(
                    PurchaseRequest.number.ilike(pattern, escape="\\"),
                    PurchaseRequest.title.ilike(pattern, escape="\\"),
                    PurchaseRequest.project_name.ilike(pattern, escape="\\"),
                )
            )
            .order_by(PurchaseRequest.id.desc()),
            lambda r: (
                r.title or r.number or "Заявка на закупку",
                _join(r.number, r.project_name, _ru(r.status)),
            ),
        )
        await add(
            "contract",
            "/srm/contracts",
            select(Contract)
            .where(
                or_(
                    Contract.number.ilike(pattern, escape="\\"),
                    Contract.title.ilike(pattern, escape="\\"),
                    Contract.supplier_name.ilike(pattern, escape="\\"),
                    Contract.project_name.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Contract.id.desc()),
            lambda c: (
                c.title or c.number or "Договор",
                _join(c.number, c.supplier_name, c.project_name),
            ),
        )
        await add(
            "order",
            "/srm/orders",
            select(PurchaseOrder)
            .where(
                or_(
                    PurchaseOrder.number.ilike(pattern, escape="\\"),
                    PurchaseOrder.supplier_name.ilike(pattern, escape="\\"),
                    PurchaseOrder.project_name.ilike(pattern, escape="\\"),
                )
            )
            .order_by(PurchaseOrder.id.desc()),
            lambda o: (
                f"Заказ {o.number}" if o.number else "Заказ",
                _join(o.supplier_name, o.project_name, _ru(o.status)),
            ),
        )
        await add(
            "invoice",
            "/srm/invoices",
            select(Invoice)
            .where(
                or_(
                    Invoice.number.ilike(pattern, escape="\\"),
                    Invoice.supplier_name.ilike(pattern, escape="\\"),
                    Invoice.project_name.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Invoice.id.desc()),
            lambda i: (
                f"Счёт {i.number}" if i.number else "Счёт",
                _join(i.supplier_name, i.project_name, _ru(i.status)),
            ),
        )
        await add(
            "supplier",
            "/srm/suppliers",
            select(Supplier)
            .where(
                or_(
                    Supplier.name.ilike(pattern, escape="\\"),
                    Supplier.inn.ilike(pattern, escape="\\"),
                    Supplier.contact_name.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Supplier.id.desc()),
            lambda s: (s.name or "Поставщик", _join(s.inn, s.contact_name)),
        )

    if has_permission(current_user, "archive.read"):
        await add(
            "archive",
            "/archive",
            select(ArchiveEntry)
            .where(
                ArchiveEntry.is_deleted.is_(False),
                or_(
                    ArchiveEntry.title.ilike(pattern, escape="\\"),
                    ArchiveEntry.description.ilike(pattern, escape="\\"),
                ),
            )
            .order_by(ArchiveEntry.occurred_at.desc()),
            lambda e: (
                e.title or "Архивная запись",
                _join(e.entry_type, e.description),
            ),
        )

    if is_admin(current_user):
        await add(
            "user",
            "/admin/users",
            select(User)
            .where(
                or_(
                    User.full_name.ilike(pattern, escape="\\"),
                    User.email.ilike(pattern, escape="\\"),
                    User.username.ilike(pattern, escape="\\"),
                )
            )
            .order_by(User.full_name.asc()),
            lambda u: (
                u.full_name or u.username or u.email,
                _join(u.email, _ru(u.role)),
            ),
        )

    return SearchResponse(query=query, items=items)
