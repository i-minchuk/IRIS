# app/modules/gamification/router.py

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.gamification.schemas import (
    LeaderboardEntry,
    NotificationResponse,
    QuestResponse,
)
from app.modules.gamification.service import BADGE_PROGRESS, GamificationService

router = APIRouter()

BADGE_DEFINITIONS = [
    {
        "id": "first_project",
        "name": "Первый проект",
        "description": "Создание первого проекта",
    },
    {
        "id": "reliable",
        "name": "Надёжный",
        "description": "5 задач подряд без просрочки",
    },
    {"id": "speedster", "name": "Скоростной", "description": "3 документа за день"},
    {"id": "quality", "name": "Качество", "description": "10 документов без замечаний"},
    {"id": "marathon", "name": "Марафонец", "description": "50 дней активной работы"},
    {
        "id": "on_time_approver",
        "name": "Точный в срок",
        "description": "10 согласований документооборота в пределах дедлайна",
    },
    # Складской контур (кладовщик и монтажники)
    {
        "id": "accurate_receiver",
        "name": "Точный приёмщик",
        "description": "10 приёмок комплектующих на склад без ошибок",
    },
    {
        "id": "picking_master",
        "name": "Мастер комплектации",
        "description": "25 заявок взято в комплектацию по проектам (включая ЗИП)",
    },
    {
        "id": "issue_pro",
        "name": "Надёжная выдача",
        "description": "20 выдач оборудования монтажным бригадам",
    },
    {
        "id": "return_pro",
        "name": "Приёмщик возвратов",
        "description": "10 возвратов от монтажников принято обратно на склад",
    },
    {
        "id": "careful_installer",
        "name": "Аккуратный монтажник",
        "description": "5 возвратов оформлено с указанием причины (брак/излишек)",
    },
    {
        "id": "productive_installer",
        "name": "Рукастый монтажник",
        "description": "10 комплектов оборудования принято в работу",
    },
]


def get_service(db: AsyncSession = Depends(get_db)) -> GamificationService:
    return GamificationService(db)


@router.get("/leaderboard", response_model=list[LeaderboardEntry])
async def leaderboard(
    *,
    current_user: User = Depends(get_current_active_user),
    service: GamificationService = Depends(get_service),
):
    """Таблица лидеров — без администраторов и директора (руководство
    в рейтинге не участвует, соревнуются исполнители всех остальных ролей)."""
    return await service.get_leaderboard(
        exclude_roles=["admin", "director", "deputy_director"]
    )


@router.get("/me")
async def my_profile(
    *,
    current_user: User = Depends(get_current_active_user),
    service: GamificationService = Depends(get_service),
):
    """Профиль геймификации текущего пользователя."""
    return await service.get_profile(current_user.id)


@router.get("/badges")
async def available_badges(
    *,
    current_user: User = Depends(get_current_active_user),
    service: GamificationService = Depends(get_service),
):
    """Список всех бейджей с прогрессом текущего пользователя
    (например, «Приёмок на склад: 7/10»)."""
    try:
        earned = {
            b.badge_id
            for b in await service.badge_repo.get_user_badges(current_user.id)
        }
    except Exception:  # noqa: BLE001
        earned = set()
    result = []
    for d in BADGE_DEFINITIONS:
        item = dict(d)
        item["earned"] = d["id"] in earned
        rule = BADGE_PROGRESS.get(d["id"])
        if rule:
            event_type, threshold, label = rule
            try:
                raw = await service.event_repo.count_by_type(
                    current_user.id, event_type
                )
                current = raw if isinstance(raw, int) else 0
            except Exception:  # noqa: BLE001
                current = 0
            item["progress_label"] = label
            item["current"] = min(current, threshold)
            item["threshold"] = threshold
        else:
            item["progress_label"] = None
            item["current"] = 0
            item["threshold"] = None
        result.append(item)
    return result


@router.get("/notifications", response_model=list[NotificationResponse])
async def get_notifications(
    *,
    current_user: User = Depends(get_current_active_user),
    service: GamificationService = Depends(get_service),
):
    """Уведомления текущего пользователя."""
    notifs = await service.notif_repo.get_user_notifications(current_user.id)
    return [
        {
            "id": n.id,
            "type": n.type,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in notifs
    ]


@router.post("/notifications/{notification_id}/read")
async def mark_notification_read(
    *,
    notification_id: int,
    current_user: User = Depends(get_current_active_user),
    service: GamificationService = Depends(get_service),
):
    """Отметить уведомление как прочитанное."""
    ok = await service.notif_repo.mark_as_read(notification_id, current_user.id)
    return {"ok": ok}


@router.get("/notifications/unread-count")
async def get_unread_count(
    *,
    current_user: User = Depends(get_current_active_user),
    service: GamificationService = Depends(get_service),
):
    """Количество непрочитанных уведомлений."""
    count = await service.notif_repo.get_unread_count(current_user.id)
    return {"count": count}


@router.get("/daily-quests", response_model=list[QuestResponse])
async def get_daily_quests(
    *,
    current_user: User = Depends(get_current_active_user),
    service: GamificationService = Depends(get_service),
):
    """Ежедневные задания пользователя."""
    quests = await service.quest_repo.get_user_daily_quests(current_user.id)
    if not quests:
        quests = await service.quest_repo.create_default_quests(current_user.id)
    return [
        {
            "id": q.id,
            "quest_type": q.quest_type,
            "title": q.title,
            "description": q.description,
            "target_count": q.target_count,
            "current_count": q.current_count,
            "reward_points": q.reward_points,
            "reward_xp": q.reward_xp,
            "is_completed": q.is_completed,
            "completed_at": q.completed_at,
        }
        for q in quests
    ]


@router.post("/daily-quests/{quest_type}/progress")
async def update_quest_progress(
    *,
    quest_type: str,
    current_user: User = Depends(get_current_active_user),
    service: GamificationService = Depends(get_service),
):
    """Обновить прогресс ежедневного задания.

    Награда начисляется только при переходе в «завершено» в этом вызове —
    повторные вызовы после завершения не дают XP (защита от самоначисления).
    """
    before = await service.quest_repo.get_by_type(current_user.id, quest_type)
    was_completed = bool(before and before.is_completed)
    quest = await service.quest_repo.update_quest_progress(current_user.id, quest_type)
    if not quest:
        raise HTTPException(status_code=404, detail="Quest not found")
    if quest.is_completed and not was_completed:
        await service.award_event(
            current_user.id,
            "quest_completed",
            points=quest.reward_points,
            xp=quest.reward_xp,
        )
        await service.combo_repo.increment_combo(current_user.id, "daily_quests")
    return {
        "id": quest.id,
        "quest_type": quest.quest_type,
        "title": quest.title,
        "description": quest.description,
        "target_count": quest.target_count,
        "current_count": quest.current_count,
        "reward_points": quest.reward_points,
        "reward_xp": quest.reward_xp,
        "is_completed": quest.is_completed,
        "completed_at": quest.completed_at,
    }
