from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.auth.models import User as UserModel
from app.modules.calendar.models import CalendarEventModel
from app.modules.calendar.schemas import (
    BirthdayEvent,
    CalendarEventCreate,
    CalendarEventResponse,
    CalendarEventUpdate,
)
from app.modules.documents.models import Document
from app.modules.operations.models import Operation
from app.modules.projects.models import Project
from app.modules.tasks.models import Task
from app.modules.tenders.models import Tender

router = APIRouter(tags=["calendar"])


def _datetime_to_date(value: datetime | None) -> date | None:
    if value is None:
        return None
    return value.date()


def _in_range(d: date, from_date: date | None, to_date: date | None) -> bool:
    if from_date is not None and d < from_date:
        return False
    if to_date is not None and d > to_date:
        return False
    return True


@router.get("/events", response_model=list[CalendarEventResponse])
async def get_calendar_events(
    from_date: Optional[date] = Query(None, description="Filter events from this date"),
    to_date: Optional[date] = Query(None, description="Filter events up to this date"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[CalendarEventResponse]:
    """Return system-wide events plus global and user-owned calendar events."""
    events: list[CalendarEventResponse] = []

    # ─── System events: projects, tasks, tenders, operations, documents ───
    # Projects
    project_result = await db.execute(select(Project))
    for project in project_result.scalars().all():
        planned_finish = _datetime_to_date(project.planned_finish)
        if planned_finish and _in_range(planned_finish, from_date, to_date):
            events.append(
                CalendarEventResponse(
                    id=f"project-deadline-{project.id}",
                    title=f"Дедлайн проекта: {project.name}",
                    date=planned_finish,
                    type="project",
                    is_global=True,
                    is_editable=False,
                    source="system",
                    details={
                        "status": project.status,
                        "customer": project.customer_name,
                        "description": project.stage,
                        "entity_id": project.id,
                    },
                )
            )
        contract_date = _datetime_to_date(project.contract_date)
        if contract_date and _in_range(contract_date, from_date, to_date):
            events.append(
                CalendarEventResponse(
                    id=f"project-start-{project.id}",
                    title=f"Старт проекта: {project.name}",
                    date=contract_date,
                    type="project",
                    is_global=True,
                    is_editable=False,
                    source="system",
                    details={
                        "status": project.status,
                        "customer": project.customer_name,
                        "description": project.stage,
                        "entity_id": project.id,
                    },
                )
            )

    # Tasks
    task_result = await db.execute(select(Task))
    for task in task_result.scalars().all():
        due_date = _datetime_to_date(task.due_date)
        if due_date and _in_range(due_date, from_date, to_date):
            events.append(
                CalendarEventResponse(
                    id=f"task-{task.id}",
                    title=task.title,
                    date=due_date,
                    type="task",
                    is_global=True,
                    is_editable=False,
                    source="system",
                    details={
                        "status": task.status,
                        "priority": task.priority,
                        "description": task.description,
                        "entity_id": task.id,
                    },
                )
            )

    # Tenders
    tender_result = await db.execute(select(Tender))
    for tender in tender_result.scalars().all():
        tender_deadline = _datetime_to_date(tender.deadline)
        if tender_deadline and _in_range(tender_deadline, from_date, to_date):
            events.append(
                CalendarEventResponse(
                    id=f"tender-{tender.id}",
                    title=tender.name,
                    date=tender_deadline,
                    type="tender",
                    is_global=True,
                    is_editable=False,
                    source="system",
                    details={
                        "status": tender.status,
                        "customer": tender.customer_name,
                        "description": tender.project_type,
                        "entity_id": tender.id,
                    },
                )
            )

    # Operations
    operation_result = await db.execute(select(Operation))
    for operation in operation_result.scalars().all():
        op_finish = _datetime_to_date(operation.planned_finish)
        if op_finish and _in_range(op_finish, from_date, to_date):
            events.append(
                CalendarEventResponse(
                    id=f"operation-{operation.id}",
                    title=f"Операция: {operation.name}",
                    date=op_finish,
                    type="operation",
                    is_global=True,
                    is_editable=False,
                    source="system",
                    details={
                        "status": operation.status,
                        "description": operation.notes,
                        "entity_id": operation.id,
                    },
                )
            )

    # Documents
    document_result = await db.execute(select(Document))
    for document in document_result.scalars().all():
        doc_end = _datetime_to_date(document.planned_end)
        if doc_end and _in_range(doc_end, from_date, to_date):
            events.append(
                CalendarEventResponse(
                    id=f"document-{document.id}",
                    title=f"Документ: {document.name}",
                    date=doc_end,
                    type="document",
                    is_global=True,
                    is_editable=False,
                    source="system",
                    details={
                        "status": document.status,
                        "description": document.doc_type,
                        "entity_id": document.id,
                    },
                )
            )

    # ─── User-created events: global + own ───
    stmt = select(CalendarEventModel).where(
        (CalendarEventModel.is_global == True)  # noqa: E712
        | (CalendarEventModel.user_id == current_user.id)
    )
    user_result = await db.execute(stmt)
    for event in user_result.scalars().all():
        event_date = _datetime_to_date(event.date)
        range_end = _datetime_to_date(event.end_date) or event_date
        if event_date is None:
            continue
        # Событие попадает в выборку, если период [date, end_date]
        # пересекается с запрошенным диапазоном
        if not _in_range(event_date, None, to_date):
            continue
        if not _in_range(range_end, from_date, None):
            continue
        events.append(
            CalendarEventResponse(
                id=f"user-{event.id}",
                title=event.title,
                date=event_date,
                end_date=range_end if event.end_date else None,
                type=event.type,
                is_global=event.is_global,
                is_editable=event.user_id == current_user.id
                or current_user.is_superuser,
                source="user",
                details={"description": event.description or ""},
            )
        )

    events.sort(key=lambda e: e.date)
    return events


@router.post(
    "/events", response_model=CalendarEventResponse, status_code=status.HTTP_201_CREATED
)
async def create_calendar_event(
    payload: CalendarEventCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> CalendarEventResponse:
    """Create a personal calendar event for the current user.

    Если задан end_date, событие действует весь период с date по end_date включительно.
    """
    if payload.end_date is not None and payload.end_date < payload.date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Дата окончания периода не может быть раньше даты начала",
        )
    event = CalendarEventModel(
        title=payload.title,
        # Явный UTC: иначе asyncpg трактует наивное время как локальное
        # и дата события сдвигается на день назад при чтении
        date=datetime.combine(payload.date, datetime.min.time(), tzinfo=timezone.utc),
        end_date=(
            datetime.combine(payload.end_date, datetime.min.time(), tzinfo=timezone.utc)
            if payload.end_date
            else None
        ),
        type=payload.type or "personal",
        description=payload.description,
        is_global=False,
        user_id=current_user.id,
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return CalendarEventResponse(
        id=f"user-{event.id}",
        title=event.title,
        date=payload.date,
        end_date=payload.end_date,
        type=event.type,
        is_global=event.is_global,
        is_editable=True,
        source="user",
        details={"description": event.description or ""},
    )


@router.patch("/events/{event_id}", response_model=CalendarEventResponse)
async def update_calendar_event(
    event_id: int,
    payload: CalendarEventUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> CalendarEventResponse:
    """Редактировать событие (название, даты/период, тип, описание).

    Может владелец события или суперпользователь.
    """
    event = await db.get(CalendarEventModel, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )
    if event.user_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )

    new_date = payload.date or _datetime_to_date(event.date)
    if "end_date" in payload.model_fields_set:
        # Явная установка/сброс периода
        new_end = payload.end_date
    else:
        new_end = _datetime_to_date(event.end_date)
    if new_date is not None and new_end is not None and new_end < new_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Дата окончания периода не может быть раньше даты начала",
        )

    if payload.title is not None:
        event.title = payload.title
    if payload.date is not None:
        event.date = datetime.combine(
            payload.date, datetime.min.time(), tzinfo=timezone.utc
        )
    if "end_date" in payload.model_fields_set:
        event.end_date = (
            datetime.combine(payload.end_date, datetime.min.time(), tzinfo=timezone.utc)
            if payload.end_date
            else None
        )
    if payload.type is not None:
        event.type = payload.type
    if payload.description is not None:
        event.description = payload.description

    await db.commit()
    await db.refresh(event)
    return CalendarEventResponse(
        id=f"user-{event.id}",
        title=event.title,
        date=_datetime_to_date(event.date),
        end_date=_datetime_to_date(event.end_date),
        type=event.type,
        is_global=event.is_global,
        is_editable=True,
        source="user",
        details={"description": event.description or ""},
    )


@router.delete("/events/{event_id}")
async def delete_calendar_event(
    event_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Delete a personal calendar event. Only owner or superuser can delete."""
    event = await db.get(CalendarEventModel, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )
    if event.user_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )
    await db.delete(event)
    await db.commit()
    return {"ok": True}


@router.get("/birthdays", response_model=list[BirthdayEvent])
async def get_calendar_birthdays(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[BirthdayEvent]:
    """Get employee birthdays for calendar display."""
    result = await db.execute(
        select(UserModel).where(
            and_(
                UserModel.birthdate.isnot(None),
                UserModel.is_active == True,  # noqa: E712
            )
        )
    )
    users = result.scalars().all()
    return [
        BirthdayEvent(
            id=f"user-{user.id}",
            name=user.full_name or user.username or user.email,
            date=user.birthdate.strftime("%m-%d"),
            role=user.role or "",
        )
        for user in users
    ]
