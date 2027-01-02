# app/modules/gamification/repository.py
from datetime import date, datetime, timezone
from typing import Dict, Optional

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.gamification.models import (
    ComboAchievement,
    DailyQuest,
    EngineerMetric,
    GamificationBadge,
    GamificationEvent,
    Notification,
)


class EngineerMetricRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_user(self, user_id: int) -> Optional[EngineerMetric]:
        result = await self.db.execute(
            select(EngineerMetric).where(EngineerMetric.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def create_or_update(self, user_id: int, **kwargs) -> EngineerMetric:
        metric = await self.get_by_user(user_id)
        if not metric:
            metric = EngineerMetric(user_id=user_id, **kwargs)
            self.db.add(metric)
        else:
            for key, value in kwargs.items():
                setattr(metric, key, value)
            metric.last_updated_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(metric)
        return metric


class GamificationEventRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_score(self, user_id: int) -> int:
        result = await self.db.execute(
            select(func.coalesce(func.sum(GamificationEvent.points_delta), 0)).where(
                GamificationEvent.user_id == user_id
            )
        )
        return result.scalar_one()

    async def count_by_type(self, user_id: int, event_type: str) -> int:
        """Количество событий заданного типа у пользователя (для бейджей)."""
        result = await self.db.execute(
            select(func.count(GamificationEvent.id)).where(
                GamificationEvent.user_id == user_id,
                GamificationEvent.event_type == event_type,
            )
        )
        return result.scalar_one() or 0

    async def get_all_users_scores(self, exclude_roles: list[str] = None) -> list[dict]:
        """Get all users with their total scores in a single JOIN query."""
        from app.modules.auth.models import User

        stmt = (
            select(
                User.id,
                User.username,
                User.email,
                User.full_name,
                User.role,
                func.coalesce(func.sum(GamificationEvent.points_delta), 0).label(
                    "score"
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                GamificationEvent.event_type
                                == "workflow_step_approved_on_time",
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("on_time_approvals"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                GamificationEvent.event_type
                                == "workflow_step_approved_late",
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("late_approvals"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                GamificationEvent.event_type == "document_sent_on_time",
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("sent_on_time"),
                func.coalesce(
                    func.sum(
                        case(
                            (GamificationEvent.event_type == "document_sent_late", 1),
                            else_=0,
                        )
                    ),
                    0,
                ).label("sent_late"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                GamificationEvent.event_type
                                == "document_approval_on_time",
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("doc_on_time"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                GamificationEvent.event_type
                                == "document_approval_late",
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("doc_late"),
            )
            .outerjoin(GamificationEvent, User.id == GamificationEvent.user_id)
            .group_by(User.id)
            .order_by(func.coalesce(func.sum(GamificationEvent.points_delta), 0).desc())
        )
        if exclude_roles:
            stmt = stmt.where(User.role.notin_(exclude_roles))
        result = await self.db.execute(stmt)
        rows = result.all()
        avg_hours = await self._avg_doc_approval_hours()
        return [
            {
                "user_id": row.id,
                "username": row.username or row.email,
                "full_name": row.full_name or row.email,
                "role": row.role,
                "score": int(row.score),
                "on_time_approvals": int(row.on_time_approvals),
                "late_approvals": int(row.late_approvals),
                "sent_on_time": int(row.sent_on_time),
                "sent_late": int(row.sent_late),
                "doc_on_time": int(row.doc_on_time),
                "doc_late": int(row.doc_late),
                "avg_approval_hours": avg_hours.get(row.id),
            }
            for row in rows
        ]

    async def _avg_doc_approval_hours(self) -> Dict[int, float]:
        """Средняя длительность согласования документов (часы) по пользователям."""
        result = await self.db.execute(
            select(GamificationEvent.user_id, GamificationEvent.meta).where(
                GamificationEvent.event_type.in_(
                    [
                        "document_approval_on_time",
                        "document_approval_late",
                    ]
                )
            )
        )
        sums: Dict[int, float] = {}
        counts: Dict[int, int] = {}
        for user_id, meta in result.all():
            hours = (meta or {}).get("hours")
            if isinstance(hours, (int, float)):
                sums[user_id] = sums.get(user_id, 0.0) + float(hours)
                counts[user_id] = counts.get(user_id, 0) + 1
        return {user_id: round(sums[user_id] / counts[user_id], 1) for user_id in sums}

    async def create(self, event: GamificationEvent) -> GamificationEvent:
        self.db.add(event)
        await self.db.commit()
        await self.db.refresh(event)
        return event


class GamificationBadgeRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_badges(self, user_id: int) -> list[GamificationBadge]:
        result = await self.db.execute(
            select(GamificationBadge)
            .where(GamificationBadge.user_id == user_id)
            .order_by(GamificationBadge.awarded_at.desc())
        )
        return list(result.scalars().all())

    async def award_badge(
        self, user_id: int, badge_id: str, name: str, description: str
    ) -> GamificationBadge:
        badge = GamificationBadge(
            user_id=user_id,
            badge_id=badge_id,
            name=name,
            description=description,
        )
        self.db.add(badge)
        await self.db.commit()
        await self.db.refresh(badge)
        return badge


class DailyQuestRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_daily_quests(self, user_id: int) -> list[DailyQuest]:
        today = date.today()
        result = await self.db.execute(
            select(DailyQuest)
            .where(DailyQuest.user_id == user_id)
            .where(func.date(DailyQuest.date) == today)
        )
        return list(result.scalars().all())

    async def get_by_type(self, user_id: int, quest_type: str) -> Optional[DailyQuest]:
        today = date.today()
        result = await self.db.execute(
            select(DailyQuest)
            .where(DailyQuest.user_id == user_id)
            .where(DailyQuest.quest_type == quest_type)
            .where(func.date(DailyQuest.date) == today)
        )
        return result.scalar_one_or_none()

    async def update_quest_progress(
        self, user_id: int, quest_type: str
    ) -> Optional[DailyQuest]:
        quest = await self.get_by_type(user_id, quest_type)
        if not quest:
            return None
        # Задание уже завершено — повторные вызовы не увеличивают счётчик
        # (защита от самоначисления XP через повторный вызов эндпоинта).
        if quest.is_completed:
            return quest
        quest.current_count += 1
        if quest.current_count >= quest.target_count:
            quest.is_completed = True
            quest.completed_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(quest)
        return quest

    async def create_default_quests(self, user_id: int) -> list[DailyQuest]:
        today = datetime.now(timezone.utc)
        quests = [
            DailyQuest(
                user_id=user_id,
                quest_type="task_completed",
                title="Заверши 3 задачи",
                description="Заверши 3 задачи сегодня",
                target_count=3,
                reward_points=10,
                reward_xp=20,
                date=today,
            ),
        ]
        for q in quests:
            self.db.add(q)
        await self.db.commit()
        for q in quests:
            await self.db.refresh(q)
        return quests


class ComboAchievementRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_active_combo(
        self, user_id: int, combo_type: str
    ) -> Optional[ComboAchievement]:
        result = await self.db.execute(
            select(ComboAchievement)
            .where(ComboAchievement.user_id == user_id)
            .where(ComboAchievement.combo_type == combo_type)
            .where(ComboAchievement.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    async def increment_combo(self, user_id: int, combo_type: str) -> ComboAchievement:
        combo = await self.get_active_combo(user_id, combo_type)
        now = datetime.now(timezone.utc)
        if not combo or combo.expires_at < now:
            combo = ComboAchievement(
                user_id=user_id,
                combo_type=combo_type,
                current_count=1,
                expires_at=now,  # simplify
                is_active=True,
            )
            self.db.add(combo)
        else:
            combo.current_count += 1
            if combo.current_count > combo.max_count:
                combo.current_count = combo.max_count
        await self.db.commit()
        await self.db.refresh(combo)
        return combo


class NotificationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_notifications(
        self, user_id: int, limit: int = 50
    ) -> list[Notification]:
        result = await self.db.execute(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def mark_as_read(self, notification_id: int, user_id: int) -> bool:
        result = await self.db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
        notif = result.scalar_one_or_none()
        if notif:
            notif.is_read = True
            await self.db.commit()
            return True
        return False

    async def get_unread_count(self, user_id: int) -> int:
        result = await self.db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read == False,  # noqa: E712
            )
        )
        return result.scalar_one()

    async def create(
        self,
        user_id: int,
        type: str,
        title: str,
        message: str,
        meta: dict | None = None,
    ) -> Notification:
        notif = Notification(
            user_id=user_id,
            type=type,
            title=title,
            message=message,
            meta=meta or {},
        )
        self.db.add(notif)
        await self.db.commit()
        await self.db.refresh(notif)
        return notif

    async def create_and_notify(
        self,
        user_id: int,
        type: str,
        title: str,
        message: str,
        user_email: str | None = None,
        email_notifications_enabled: bool = False,
        telegram_chat_id: str | None = None,
        meta: dict | None = None,
    ) -> Notification:
        notif = await self.create(user_id, type, title, message, meta=meta)
        if user_email and email_notifications_enabled:
            from app.core.email import send_notification_email

            await send_notification_email(
                user_email,
                type,
                {"task_title": title, "days": 1},
            )
        if telegram_chat_id:
            from app.core.telegram import send_telegram_message

            await send_telegram_message(
                telegram_chat_id,
                f"🔔 <b>{title}</b>\n{message}",
            )
        return notif
