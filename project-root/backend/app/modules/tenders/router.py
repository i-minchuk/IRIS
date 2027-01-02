"""Tenders API router."""

import logging
import os
import uuid
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import invalidate_cache
from app.core.config import settings
from app.core.permissions import redact_finance, require_permission
from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.projects.models import Project
from app.modules.tasks.models import Task
from app.modules.tenders.calculator import calculate_tender
from app.modules.tenders.models import Tender, TenderDocumentPreview
from app.modules.tenders.schemas import (
    PaginatedTenderList,
    PaginationParams,
    PortfolioSummary,
    TenderBulkImportItem,
    TenderBulkImportResponse,
    TenderCalculateResponse,
    TenderCreate,
    TenderCreateResponse,
    TenderDetail,
    TenderDocumentPreviewCreate,
    TenderDocumentPreviewResponse,
    TenderListItem,
    TenderProjectCreateResponse,
    TenderStageResponse,
    TenderStageUpdate,
    TenderTaskItem,
    TenderUpdate,
)

router = APIRouter(
    tags=["tenders"],
    # Весь контур тендеров — только для ролей с tenders.read
    # (руководство, тендерный отдел/МТО, ГИП). Остальным тендеры не показываем.
    dependencies=[Depends(require_permission("tenders.read"))],
)
logger = logging.getLogger(__name__)


def _iso_or_none(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


async def _next_kp_number(db: AsyncSession) -> str:
    """Следующий номер КП: последовательный в течение календарного года.

    С 1 января нового года счёт начинается заново. Формат «КП-<N>-<ГОД>».
    """
    year = datetime.now().year
    result = await db.execute(
        select(func.count(Tender.id)).where(extract("year", Tender.created_at) == year)
    )
    seq = (result.scalar() or 0) + 1
    return f"КП-{seq}-{year}"


def _tender_detail(tender: Tender) -> TenderDetail:
    return TenderDetail(
        id=tender.id,
        kp_number=tender.kp_number,
        project_id=tender.project_id,
        name=tender.name,
        customer_name=tender.customer_name,
        project_type=tender.project_type,
        volume=tender.volume,
        complexity=tender.complexity,
        standards=tender.standards,
        scope_items=tender.scope_items,
        standard_files=tender.standard_files,
        start_date=_iso_or_none(tender.start_date),
        deadline=_iso_or_none(tender.deadline),
        duration_months=tender.duration_months,
        nmc=tender.nmc,
        our_price=tender.our_price,
        margin_pct=tender.margin_pct,
        probability=tender.probability,
        platform=tender.platform,
        region=tender.region,
        responsible_id=tender.responsible_id,
        auction_end_time=_iso_or_none(tender.auction_end_time),
        stage=tender.stage,
        loss_reason=tender.loss_reason,
        calculated_hours=tender.calculated_hours,
        calculated_cost=tender.calculated_cost,
        team_size=tender.team_size,
        team_composition=tender.team_composition,
        status=tender.status,
        created_at=_iso_or_none(tender.created_at),
    )


@router.get("", response_model=PaginatedTenderList)
async def list_tenders(
    status: Optional[str] = None,
    stage: Optional[str] = None,
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    # Build count query
    count_query = select(func.count(Tender.id))
    if status:
        count_query = count_query.where(Tender.status == status)
    if stage:
        count_query = count_query.where(Tender.stage == stage)
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Build data query with pagination
    query = select(Tender)
    if status:
        query = query.where(Tender.status == status)
    if stage:
        query = query.where(Tender.stage == stage)
    offset = (pagination.page - 1) * pagination.page_size
    query = (
        query.order_by(Tender.created_at.desc())
        .offset(offset)
        .limit(pagination.page_size)
    )
    result = await db.execute(query)
    tenders = result.scalars().all()

    items = [
        TenderListItem(
            id=t.id,
            kp_number=t.kp_number,
            name=t.name,
            customer_name=t.customer_name,
            project_type=t.project_type,
            status=t.status,
            stage=t.stage,
            nmc=t.nmc,
            our_price=t.our_price,
            margin_pct=t.margin_pct,
            probability=t.probability,
            platform=t.platform,
            region=t.region,
            deadline=_iso_or_none(t.deadline),
            auction_end_time=_iso_or_none(t.auction_end_time),
            responsible_id=t.responsible_id,
            calculated_cost=t.calculated_cost,
            created_at=_iso_or_none(t.created_at),
        )
        for t in tenders
    ]

    items = redact_finance(items, TenderListItem, current_user)

    pages = (total + pagination.page_size - 1) // pagination.page_size
    return PaginatedTenderList(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        pages=pages,
    )


@router.get("/next-kp-number")
async def next_kp_number(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Номер КП, который будет присвоен следующему тендеру (для превью)."""
    return {"kp_number": await _next_kp_number(db)}


# ── Вложения применяемых стандартов ──────────────────────────────
# Роуты объявлены ДО /{tender_id}, чтобы «standard-attachments» не
# попадало в int-параметр.

_ALLOWED_STANDARD_EXT = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".djvu"}


def _standard_attachments_dir() -> str:
    path = os.path.join(settings.IRIS_STORAGE_ROOT, "tender_standards")
    os.makedirs(path, exist_ok=True)
    return path


@router.post("/standard-attachments")
async def upload_standard_attachment(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
):
    """Загрузить файл стандарта до создания тендера.

    Возвращает {file_name, stored_name}; stored_name передаётся при создании
    тендера в standard_files: [{standard, file_name, stored_name}].
    """
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in _ALLOWED_STANDARD_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"Недопустимый тип файла {ext!r}. Разрешены: {sorted(_ALLOWED_STANDARD_EXT)}",
        )
    stored_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(_standard_attachments_dir(), stored_name)
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    return {"file_name": file.filename, "stored_name": stored_name}


@router.get("/standard-attachments/{stored_name}")
async def download_standard_attachment(
    stored_name: str,
    current_user: User = Depends(get_current_active_user),
):
    """Скачать ранее загруженный файл стандарта."""
    if (
        not stored_name
        or "/" in stored_name
        or "\\" in stored_name
        or ".." in stored_name
    ):
        raise HTTPException(status_code=400, detail="Некорректное имя файла")
    file_path = os.path.join(_standard_attachments_dir(), stored_name)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Файл не найден")
    return FileResponse(file_path, filename=stored_name)


@router.get("/portfolio-summary", response_model=PortfolioSummary)
async def portfolio_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Summary KPI for tender portfolio dashboard."""
    result = await db.execute(select(Tender))
    tenders = result.scalars().all()

    active_stages = {
        "new",
        "qualification",
        "preparation",
        "approval",
        "submitted",
        "auction",
        "waiting",
    }
    active = [t for t in tenders if t.stage in active_stages]
    won = [t for t in tenders if t.stage == "won"]
    [t for t in tenders if t.stage == "lost"]
    auction_now = [t for t in tenders if t.stage == "auction"]

    total_nmc = sum(t.nmc or 0 for t in active)
    total_won = sum(t.our_price or t.nmc or 0 for t in won)

    submitted_count = len(
        [
            t
            for t in tenders
            if t.stage in ("submitted", "auction", "waiting", "won", "lost")
        ]
    )
    win_rate = round(len(won) / submitted_count * 100, 1) if submitted_count else 0

    pipeline = {}
    for stage in [
        "new",
        "qualification",
        "preparation",
        "approval",
        "submitted",
        "auction",
        "waiting",
        "won",
        "lost",
        "contract",
    ]:
        stage_tenders = [t for t in tenders if t.stage == stage]
        pipeline[stage] = {
            "count": len(stage_tenders),
            "sum_nmc": sum(t.nmc or 0 for t in stage_tenders),
        }

    from app.core.permissions import has_permission as _has_perm

    show_finance = _has_perm(current_user, "finance.read")
    return PortfolioSummary(
        active_count=len(active),
        active_sum=round(total_nmc, 2) if show_finance else 0,
        won_count=len(won),
        won_sum=round(total_won, 2) if show_finance else 0,
        win_rate=win_rate,
        auction_now=len(auction_now),
        pipeline=pipeline
        if show_finance
        else {
            stage: {"count": data["count"], "sum_nmc": 0}
            for stage, data in pipeline.items()
        },
    )


def _parse_date(value):
    """Преобразует строку даты в datetime для SQLAlchemy / PostgreSQL."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, str):
        # HTML date input: '2025-08-01' или ISO: '2025-08-01T00:00:00'
        if len(value) == 10:
            return datetime.strptime(value, "%Y-%m-%d")
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return None


@router.post("", response_model=TenderCreateResponse)
async def create_tender(
    data: TenderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    tender = Tender(
        kp_number=await _next_kp_number(db),
        name=data.name,
        customer_name=data.customer_name,
        project_type=data.project_type,
        volume=data.volume,
        volume_unit=data.volume_unit,
        complexity=data.complexity,
        standards=data.standards or [],
        scope_items=data.scope_items or [],
        standard_files=data.standard_files or [],
        start_date=data.start_date,
        deadline=data.deadline,
        duration_months=data.duration_months,
        nmc=data.nmc,
        our_price=data.our_price,
        margin_pct=data.margin_pct,
        probability=data.probability,
        platform=data.platform,
        region=data.region,
        responsible_id=data.responsible_id,
        auction_end_time=data.auction_end_time,
        stage=data.stage,
        calculated_hours=data.calculated_hours,
        calculated_cost=data.calculated_cost,
        team_size=data.team_size,
        team_composition=data.team_composition or {},
        status="draft",
        created_by_id=current_user.id,
    )
    db.add(tender)
    await db.commit()
    await db.refresh(tender)
    await invalidate_cache("cache:*trend*")
    await invalidate_cache("cache:*dashboard*")
    # Геймификация: баллы за создание тендера
    try:
        from app.modules.gamification.service import GamificationService

        await GamificationService(db).award_event(
            user_id=current_user.id,
            event_type="tender_created",
            points=10,
            xp=10,
            comment=f"Создан тендер: {tender.name}",
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Gamification award failed for tender %s: %s", tender.id, exc)
    return TenderCreateResponse(
        id=tender.id,
        kp_number=tender.kp_number,
        name=tender.name,
        status=tender.status,
        stage=tender.stage,
        calculated_cost=tender.calculated_cost,
    )


@router.post("/import", response_model=TenderBulkImportResponse, status_code=201)
async def import_tenders(
    items: list[TenderBulkImportItem],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Массовый импорт тендеров (Excel разбирается на клиенте, сюда — JSON).

    Строки без названия пропускаются. Ответственный ищется по ФИО или логину.
    """
    created_items = []
    skipped = 0

    # Карта пользователей для responsible_name
    users = (await db.execute(select(User))).scalars().all()
    users_by_name = {}
    for u in users:
        if u.full_name:
            users_by_name[u.full_name.strip().lower()] = u.id
        if u.username:
            users_by_name[u.username.strip().lower()] = u.id

    for item in items:
        if not item.name or not item.name.strip():
            skipped += 1
            continue
        responsible_id = None
        if item.responsible_name:
            responsible_id = users_by_name.get(item.responsible_name.strip().lower())

        tender = Tender(
            kp_number=await _next_kp_number(db),
            name=item.name.strip(),
            customer_name=(item.customer_name or "").strip() or "—",
            project_type=(item.project_type or "KM").strip(),
            volume=item.volume,
            volume_unit=item.volume_unit,
            deadline=_parse_date(item.deadline),
            nmc=item.nmc,
            our_price=item.our_price,
            stage=item.stage or "new",
            platform=item.platform,
            region=item.region,
            responsible_id=responsible_id,
            status="draft",
            created_by_id=current_user.id,
        )
        db.add(tender)
        await db.flush()
        created_items.append(
            {
                "id": tender.id,
                "kp_number": tender.kp_number,
                "name": tender.name,
            }
        )

    await db.commit()
    await invalidate_cache("cache:*trend*")
    await invalidate_cache("cache:*dashboard*")
    return TenderBulkImportResponse(
        created=len(created_items),
        skipped=skipped,
        items=created_items,
    )


@router.get("/export")
async def export_tenders(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Экспорт всех тендеров в Excel (openpyxl)."""
    import io

    from fastapi.responses import StreamingResponse
    from openpyxl import Workbook

    result = await db.execute(select(Tender).order_by(Tender.id.desc()))
    tenders = result.scalars().all()

    wb = Workbook()
    ws = wb.active
    ws.title = "Тендеры"
    ws.append(
        [
            "ID",
            "№ КП",
            "Название",
            "Заказчик",
            "Тип проекта",
            "Объём",
            "Ед. изм.",
            "Стадия",
            "Статус",
            "НМЦ",
            "Наша цена",
            "Дедлайн",
            "Регион",
            "Площадка",
            "Дата создания",
        ]
    )
    for t in tenders:
        ws.append(
            [
                t.id,
                t.kp_number,
                t.name,
                t.customer_name,
                t.project_type,
                t.volume,
                t.volume_unit,
                t.stage,
                t.status,
                float(t.nmc) if t.nmc is not None else None,
                float(t.our_price) if t.our_price is not None else None,
                t.deadline.date().isoformat() if t.deadline else None,
                t.region,
                t.platform,
                t.created_at.date().isoformat() if t.created_at else None,
            ]
        )

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    filename = f"tenders_export_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.patch("/{tender_id}/stage", response_model=TenderStageResponse)
async def update_tender_stage(
    tender_id: int,
    data: TenderStageUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    # Lock the row to prevent race condition on project creation
    result = await db.execute(
        select(Tender).where(Tender.id == tender_id).with_for_update()
    )
    tender = result.scalar_one_or_none()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    new_stage = data.stage
    new_status = data.status
    if new_stage:
        tender.stage = new_stage
        # Синхронизация статуса со стадией: выигранный/проигранный тендер
        # должен иметь соответствующий status (по нему фильтруют /srm/won-projects,
        # аналитика и списки тендеров).
        if new_stage == "won" and not new_status:
            new_status = "won"
        elif new_stage == "lost" and not new_status:
            new_status = "lost"
    if new_status:
        tender.status = new_status
    if data.our_price is not None:
        tender.our_price = data.our_price
    if data.margin_pct is not None:
        tender.margin_pct = data.margin_pct
    if data.probability is not None:
        tender.probability = data.probability
    await db.commit()

    # Геймификация: баллы за продвижение тендера по этапу/статусу
    if new_stage or new_status:
        try:
            from app.modules.gamification.service import GamificationService

            await GamificationService(db).award_event(
                user_id=current_user.id,
                event_type="tender_stage_advanced",
                points=5,
                xp=5,
                comment=(
                    f"Тендер «{tender.name}»: этап {new_stage or tender.stage}"
                    + (f", статус {new_status}" if new_status else "")
                ),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Gamification award failed for tender %s: %s", tender_id, exc
            )

    # Auto-create project when tender is won and no project linked yet
    project_created = None
    if new_stage == "won" and tender.project_id is None:
        project = Project(
            name=tender.name,
            code=f"PRJ-{tender.id:04d}",
            customer_name=tender.customer_name,
            contract_number=tender.kp_number,
            status="active",
            stage=tender.project_type,
            planned_finish=tender.deadline,
            variables={
                "tender_id": tender.id,
                "kp_number": tender.kp_number,
                "project_type": tender.project_type,
                "scope_items": tender.scope_items or [],
                "standards": tender.standards or [],
            },
            created_by_id=current_user.id,
        )
        db.add(project)
        await db.commit()
        await db.refresh(project)
        tender.project_id = project.id
        await db.commit()
        project_created = {
            "id": project.id,
            "name": project.name,
            "code": project.code,
        }

    await invalidate_cache("cache:*trend*")
    await invalidate_cache("cache:*dashboard*")
    return TenderStageResponse(
        id=tender.id,
        stage=tender.stage,
        status=tender.status,
        project_created=project_created,
    )


@router.get("/{tender_id}", response_model=TenderDetail)
async def get_tender(
    tender_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Tender).where(Tender.id == tender_id))
    tender = result.scalar_one_or_none()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    return redact_finance(_tender_detail(tender), TenderDetail, current_user)


@router.patch("/{tender_id}", response_model=TenderDetail)
async def update_tender(
    tender_id: int,
    data: TenderUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Полное обновление полей тендера (редактирование из формы)."""
    result = await db.execute(select(Tender).where(Tender.id == tender_id))
    tender = result.scalar_one_or_none()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(tender, field, value)
    await db.commit()
    await db.refresh(tender)
    await invalidate_cache("cache:*trend*")
    await invalidate_cache("cache:*dashboard*")
    return _tender_detail(tender)


@router.post(
    "/{tender_id}/generate-preview", response_model=TenderDocumentPreviewResponse
)
async def generate_preview(
    tender_id: int,
    data: TenderDocumentPreviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    preview = TenderDocumentPreview(
        tender_id=tender_id,
        doc_type=data.doc_type,
        name=data.name,
        format=data.format,
        content_data=data.content_data or {},
        preview_url=data.preview_url,
    )
    db.add(preview)
    await db.commit()
    await db.refresh(preview)
    return TenderDocumentPreviewResponse(
        id=preview.id,
        doc_type=preview.doc_type,
        name=preview.name,
    )


@router.post("/{tender_id}/calculate", response_model=TenderCalculateResponse)
async def calculate_tender_endpoint(
    tender_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Calculate workload, team and load chart for a tender."""
    result = await db.execute(select(Tender).where(Tender.id == tender_id))
    tender = result.scalar_one_or_none()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    calc = calculate_tender(
        project_type=tender.project_type or "KM",
        # Проектирование: объёма в м² может не быть — считаем по составу работ
        volume=tender.volume or max(len(tender.scope_items or []), 1),
        volume_unit=tender.volume_unit or "unit",
        complexity=tender.complexity or "medium",
        standards=tender.standards or [],
        duration_months=tender.duration_months,
    )

    # Update tender with calculated values
    tender.calculated_hours = calc["total_hours"]
    tender.team_size = calc["team_size"]
    tender.team_composition = calc["team_composition"]
    tender.duration_months = calc["duration_months"]
    await db.commit()

    return TenderCalculateResponse(
        tender_id=tender.id,
        name=tender.name,
        total_hours=calc["total_hours"],
        team_size=calc["team_size"],
        team_composition=calc["team_composition"],
        duration_months=calc["duration_months"],
        load_chart=calc["monthly_load"],
    )


@router.post("/{tender_id}/create-project", response_model=TenderProjectCreateResponse)
async def create_project_from_tender(
    tender_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a Project from a won/contract tender and link them."""
    result = await db.execute(select(Tender).where(Tender.id == tender_id))
    tender = result.scalar_one_or_none()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    if tender.project_id is not None:
        raise HTTPException(
            status_code=409, detail="Project already created for this tender"
        )

    datetime.utcnow()
    project = Project(
        name=tender.name,
        code=f"PRJ-{tender.id:04d}",
        customer_name=tender.customer_name,
        status="active",
        stage=tender.project_type,
        planned_finish=tender.deadline,
        created_by_id=current_user.id,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)

    tender.project_id = project.id
    await db.commit()
    await invalidate_cache("cache:*portfolio*")
    await invalidate_cache("cache:*dashboard*")

    return TenderProjectCreateResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        customer_name=project.customer_name,
        status=project.status,
        stage=project.stage,
        planned_finish=project.planned_finish.isoformat()
        if project.planned_finish
        else None,
        created_at=project.created_at.isoformat() if project.created_at else None,
    )


@router.get("/{tender_id}/tasks", response_model=list[TenderTaskItem])
async def get_tender_tasks(
    tender_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get tasks linked to a tender via project_id."""
    result = await db.execute(select(Tender).where(Tender.id == tender_id))
    tender = result.scalar_one_or_none()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    tasks_result = await db.execute(
        select(Task)
        .options(selectinload(Task.assignee))
        .where(Task.task_data["tender_id"].as_integer() == tender_id)
    )
    tasks = tasks_result.scalars().all()

    return [
        TenderTaskItem(
            id=t.id,
            tender_id=tender_id,
            title=t.title,
            assignee=t.assignee.full_name if t.assignee else None,
            due_date=_iso_or_none(t.due_date),
            status=t.status,
            priority=t.priority,
        )
        for t in tasks
    ]
