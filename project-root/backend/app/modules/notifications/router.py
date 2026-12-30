# app/modules/notifications/router.py
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.email import send_email
from app.core.enums import TaskStatus
from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.calendar.models import CalendarEventModel
from app.modules.gamification.models import Notification
from app.modules.gamification.repository import NotificationRepository
from app.modules.notifications.schemas import (
    NotificationDeleteResponse,
    NotificationListResponse,
    NotificationReadResponse,
    NotificationResponse,
)
from app.modules.tasks.models import Task

logger = logging.getLogger(__name__)

router = APIRouter()


def get_notif_repo(db: AsyncSession = Depends(get_db)) -> NotificationRepository:
    return NotificationRepository(db)


DUE_SOON_TYPE = "task_due_soon"


async def _ensure_due_soon_notifications(
    db: AsyncSession, user: User, repo: NotificationRepository
) -> None:
    """Лениво создаёт уведомления о сроках задач при чтении ленты.

    Два окна: «сегодня» (задачи, созданные сегодня на сегодня) и «завтра»
    (за день до срока). Охватывает производственные задачи
    (исполнитель/постановщик — текущий пользователь) и события календаря
    (владелец). Дедупликация — по ключу (source, source_id, due) в meta:
    одно уведомление на задачу в день.
    """
    try:
        today = datetime.now(timezone.utc).date()
        tomorrow = today + timedelta(days=1)
        # Границы обоих окон одним диапазоном [сегодня 00:00, послезавтра 00:00)
        window_start = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
        window_end = window_start + timedelta(days=2)

        result = await db.execute(
            select(Notification).where(
                Notification.user_id == user.id,
                Notification.type == DUE_SOON_TYPE,
            )
        )
        notified: set[tuple] = set()
        for n in result.scalars().all():
            meta = n.meta or {}
            notified.add(
                (meta.get("source"), meta.get("source_id"), meta.get("due"))
            )

        async def push(
            source: str,
            source_id: int,
            due: date,
            title: str,
            message: str,
            link: str,
        ) -> None:
            due_str = due.isoformat()
            if (source, source_id, due_str) in notified:
                return
            await repo.create(
                user.id,
                DUE_SOON_TYPE,
                title,
                message,
                meta={
                    "link": link,
                    "source": source,
                    "source_id": source_id,
                    "due": due_str,
                },
            )
            notified.add((source, source_id, due_str))

        def day_word(due: date) -> str:
            return "Сегодня" if due == today else "Завтра"

        # 1. Производственные задачи со сроком сегодня или завтра
        task_result = await db.execute(
            select(Task).where(
                Task.due_date.isnot(None),
                Task.due_date >= window_start,
                Task.due_date < window_end,
                Task.status.notin_([TaskStatus.DONE, TaskStatus.CANCELLED]),
            )
        )
        for task in task_result.scalars().all():
            if user.id not in (task.assignee_id, task.creator_id):
                continue
            due = task.due_date.date()
            word = day_word(due)
            await push(
                "task",
                task.id,
                due,
                f"{word} срок задачи: {task.title}",
                f"Срок исполнения — {word.lower()}, {due.strftime('%d.%m.%Y')}.",
                "/my-tasks",
            )

        # 2. События календаря (инвентаризации, приёмки и др.) —
        #    срок = конец периода (end_date) или дата события
        cal_result = await db.execute(
            select(CalendarEventModel).where(
                CalendarEventModel.user_id == user.id
            )
        )
        for event in cal_result.scalars().all():
            effective_end = event.end_date or event.date
            effective_end = effective_end.date() if effective_end else None
            if effective_end not in (today, tomorrow):
                continue
            word = day_word(effective_end)
            await push(
                "calendar",
                event.id,
                effective_end,
                f"{word} срок: {event.title}",
                f"Событие календаря — {word.lower()}, {effective_end.strftime('%d.%m.%Y')}.",
                "/dashboard",
            )
    except Exception as exc:  # noqa: BLE001 — уведомления не должны ломать ленту
        logger.warning("Failed to ensure due-soon notifications: %s", exc)


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    *,
    current_user: User = Depends(get_current_active_user),
    repo: NotificationRepository = Depends(get_notif_repo),
):
    """Список уведомлений текущего пользователя."""
    await _ensure_due_soon_notifications(repo.db, current_user, repo)
    notifs = await repo.get_user_notifications(current_user.id, limit=100)
    unread_count = await repo.get_unread_count(current_user.id)
    items = [
        NotificationResponse(
            id=n.id,
            type=n.type,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at,
            meta=n.meta,
        )
        for n in notifs
    ]
    return NotificationListResponse(items=items, unread_count=unread_count)


@router.patch("/{notification_id}/read", response_model=NotificationReadResponse)
async def mark_notification_read(
    *,
    notification_id: int,
    current_user: User = Depends(get_current_active_user),
    repo: NotificationRepository = Depends(get_notif_repo),
):
    """Отметить уведомление как прочитанное."""
    ok = await repo.mark_as_read(notification_id, current_user.id)
    if not ok:
        raise HTTPException(status_code=404, detail="Notification not found")
    return NotificationReadResponse(ok=True)


@router.patch("/read-all", response_model=NotificationReadResponse)
async def mark_all_notifications_read(
    *,
    current_user: User = Depends(get_current_active_user),
    repo: NotificationRepository = Depends(get_notif_repo),
):
    """Отметить все уведомления пользователя как прочитанные."""
    notifs = await repo.get_user_notifications(current_user.id, limit=1000)
    for n in notifs:
        if not n.is_read:
            n.is_read = True
    await repo.db.commit()
    return NotificationReadResponse(ok=True)


@router.delete("/{notification_id}", response_model=NotificationDeleteResponse)
async def delete_notification(
    *,
    notification_id: int,
    current_user: User = Depends(get_current_active_user),
    repo: NotificationRepository = Depends(get_notif_repo),
):
    """Удалить уведомление."""
    from sqlalchemy import select

    from app.modules.gamification.models import Notification

    result = await repo.db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    notif = result.scalar_one_or_none()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    await repo.db.delete(notif)
    await repo.db.commit()
    return NotificationDeleteResponse(ok=True)


@router.post("/test-email")
async def test_email(
    to: str,
    current_user: User = Depends(get_current_active_user),
):
    await send_email(to, "Тест", "<h1>Тестовое письмо</h1>")
    return {"status": "sent"}
