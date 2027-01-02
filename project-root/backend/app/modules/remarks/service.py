"""Remark service - business logic for issue tracking."""

import logging
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.auth.models import User
from app.modules.gamification.service import GamificationService
from app.modules.remarks.models import (
    Remark,
    RemarkComment,
    RemarkPriority,
    RemarkStatus,
    RemarkTag,
    remark_tag_links,
)
from app.modules.remarks.schemas import (
    RemarkAction,
    RemarkCreate,
    RemarkFilter,
    RemarkStatistics,
    RemarkUpdate,
)
from app.modules.workflow.schemas import WorkflowInstanceCreate
from app.modules.workflow.service import WorkflowService

logger = logging.getLogger(__name__)


class RemarkServiceError(Exception):
    """Base exception for remark service."""

    pass


class RemarkNotFoundError(RemarkServiceError):
    """Remark not found."""

    pass


class RemarkCommentNotFoundError(RemarkServiceError):
    """Remark comment not found."""

    pass


class RemarkTagNotFoundError(RemarkServiceError):
    """Remark tag not found."""

    pass


class RemarkService:
    """Service for remark management."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ==================== Remark CRUD ====================

    async def create_remark(self, remark_data: RemarkCreate, author_id: int) -> Remark:
        """Create a new remark with history entry."""
        try:
            remark = Remark(
                project_id=remark_data.project_id,
                document_id=remark_data.document_id,
                revision_id=remark_data.revision_id,
                workflow_step_id=remark_data.workflow_step_id,
                source=remark_data.source,
                status=RemarkStatus.NEW,
                priority=remark_data.priority,
                category=remark_data.category,
                title=remark_data.title,
                description=remark_data.description,
                location_ref=remark_data.location_ref,
                process_task_id=remark_data.process_task_id,
                author_id=author_id,
                assignee_id=remark_data.assignee_id,
                due_date=remark_data.due_date,
                history=[
                    {
                        "action": "created",
                        "user_id": author_id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "old_status": None,
                        "new_status": RemarkStatus.NEW.value,
                        "comment": "Замечание создано",
                    }
                ],
            )

            # Add tags
            if remark_data.tag_ids:
                for tag_id in remark_data.tag_ids:
                    tag = await self.db.get(RemarkTag, tag_id)
                    if tag:
                        remark.tags.append(tag)

            self.db.add(remark)
            await self.db.commit()
            await self.db.refresh(remark)
            await self.db.refresh(remark, ["tags"])

            # Геймификация: баллы автору за создание замечания
            try:
                await GamificationService(self.db).award_event(
                    user_id=author_id,
                    event_type="remark_created",
                    points=3,
                    xp=3,
                    comment=f"Создано замечание: {remark.title}",
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Gamification award failed for remark %s: %s", remark.id, exc
                )

            # Auto-start workflow for new/open remarks
            await self._maybe_start_workflow(remark, author_id)

            # Уведомляем исполнителя замечания
            await self._notify_assignee(remark, author_id)

            logger.info(f"Remark created: {remark.id}")
            return remark

        except SQLAlchemyError as e:
            await self.db.rollback()
            logger.error(f"Error creating remark: {e}")
            raise RemarkServiceError(f"Failed to create remark: {e}")

    async def _notify_assignee(self, remark: Remark, author_id: int) -> None:
        """Уведомление исполнителя о новом замечании (in-app + email + telegram)."""
        if not remark.assignee_id or remark.assignee_id == author_id:
            return
        assignee = await self.db.get(User, remark.assignee_id)
        if assignee is None:
            return
        from app.modules.gamification.repository import NotificationRepository

        priority_labels = {
            "low": "Низкий",
            "medium": "Средний",
            "high": "Высокий",
            "critical": "Критичный",
        }
        priority_value = getattr(remark.priority, "value", remark.priority)
        priority = priority_labels.get(priority_value, str(priority_value))
        await NotificationRepository(self.db).create_and_notify(
            user_id=assignee.id,
            type="remark_created",
            title=f"Новое замечание: {remark.title}",
            message=f"Приоритет: {priority}. {remark.description[:200]}",
            user_email=assignee.email,
            email_notifications_enabled=assignee.email_notifications_enabled,
            telegram_chat_id=assignee.telegram_chat_id,
            meta={"link": "/remarks", "remark_id": str(remark.id)},
        )

    async def _maybe_start_workflow(self, remark: Remark, user_id: int) -> None:
        """Start approval workflow for a remark if applicable."""
        # Only start workflow for remarks that are new/open and have a project or document
        if remark.status not in (RemarkStatus.NEW, RemarkStatus.IN_PROGRESS):
            return

        workflow_service = WorkflowService(self.db)

        # Find default template
        from app.modules.workflow.models import WorkflowTemplate

        result = await self.db.execute(
            select(WorkflowTemplate)
            .where(WorkflowTemplate.is_active.is_(True))
            .order_by(WorkflowTemplate.is_default.desc())
            .limit(1)
        )
        template = result.scalar_one_or_none()

        if not template:
            logger.info(f"No workflow template found for remark {remark.id}")
            return

        try:
            instance_data = WorkflowInstanceCreate(
                template_id=template.id,
                document_id=remark.document_id,
                project_id=remark.project_id,
                launch_comment=f"Автоматический запуск по замечанию: {remark.title}",
            )
            instance = await workflow_service.create_instance(instance_data, user_id)

            remark.workflow_instance_id = instance.id
            await self.db.commit()

            logger.info(f"Workflow {instance.id} started for remark {remark.id}")
        except Exception as e:
            logger.error(f"Failed to start workflow for remark {remark.id}: {e}")
            # Don't fail remark creation if workflow fails

    async def get_remark(self, remark_id: UUID) -> Optional[Remark]:
        """Get remark by ID with all relationships."""
        result = await self.db.execute(select(Remark).where(Remark.id == remark_id))
        remark = result.scalar_one_or_none()

        if remark:
            # Load related data
            await self.db.refresh(remark, ["tags"])
            await self.db.refresh(remark, ["comments"])

        return remark

    async def to_response(self, remark: Remark) -> Dict[str, Any]:
        """Собрать dict под RemarkResponse (имена связей + счётчики).

        ORM-модель не содержит author_name/assignee_name/comments_count,
        поэтому сериализуем вручную с eager-загрузкой связей.
        """
        result = await self.db.execute(
            select(Remark)
            .where(Remark.id == remark.id)
            .options(
                selectinload(Remark.author),
                selectinload(Remark.assignee),
                selectinload(Remark.resolved_by_user),
                selectinload(Remark.project),
                selectinload(Remark.document),
                selectinload(Remark.tags),
            )
        )
        remark = result.scalar_one()
        comments_count = (
            await self.db.execute(
                select(func.count(RemarkComment.id)).where(
                    RemarkComment.remark_id == remark.id
                )
            )
        ).scalar_one()

        # Обогащаем history именами пользователей (в БД хранятся только id)
        history = [dict(h) for h in (remark.history or [])]
        history_user_ids = {h.get("user_id") for h in history if h.get("user_id")}
        if history_user_ids:
            rows = (
                (
                    await self.db.execute(
                        select(User).where(User.id.in_(history_user_ids))
                    )
                )
                .scalars()
                .all()
            )
            history_names = {u.id: (u.full_name or u.username) for u in rows}
            for h in history:
                uid = h.get("user_id")
                h["user_name"] = history_names.get(uid) or f"Пользователь #{uid}"
        else:
            for h in history:
                h.setdefault("user_name", "—")

        def user_name(u: Optional[User]) -> Optional[str]:
            if u is None:
                return None
            return u.full_name or u.username

        return {
            "id": remark.id,
            "project_id": remark.project_id,
            "project_name": remark.project.name if remark.project else None,
            "document_id": remark.document_id,
            "document_name": remark.document.name if remark.document else None,
            "revision_id": remark.revision_id,
            "workflow_step_id": remark.workflow_step_id,
            "workflow_instance_id": remark.workflow_instance_id,
            "source": remark.source,
            "status": remark.status,
            "priority": remark.priority,
            "category": remark.category,
            "title": remark.title,
            "description": remark.description,
            "location_ref": remark.location_ref,
            "process_task_id": remark.process_task_id,
            "author_id": remark.author_id,
            "author_name": user_name(remark.author)
            or f"Пользователь #{remark.author_id}",
            "assignee_id": remark.assignee_id,
            "assignee_name": user_name(remark.assignee),
            "due_date": remark.due_date,
            "resolution": remark.resolution,
            "resolved_by": remark.resolved_by,
            "resolved_by_name": user_name(remark.resolved_by_user),
            "resolved_at": remark.resolved_at,
            "parent_id": remark.parent_id,
            "related_remark_ids": remark.related_remark_ids or [],
            "attachments": remark.attachments or [],
            "history": history,
            "tags": [t.id for t in remark.tags],
            "comments_count": comments_count,
            "created_at": remark.created_at,
            "updated_at": remark.updated_at,
        }

    async def list_remarks(
        self,
        filters: RemarkFilter,
        current_user_id: Optional[int] = None,
        scope_user_id: Optional[int] = None,
    ) -> Tuple[List[Remark], int]:
        """List remarks with filtering and pagination."""
        query = select(Remark)

        # Apply filters
        conditions = []

        # Объектный уровень (этап 3): scoped-роли — свои замечания + замечания
        # документов/проектов своей привязки
        if scope_user_id is not None:
            from sqlalchemy import select as _select

            from app.modules.documents.crud import user_document_access_clause
            from app.modules.documents.models import Document

            doc_clause = user_document_access_clause(scope_user_id)
            accessible_docs = _select(Document.id).where(doc_clause)
            accessible_projects = (
                _select(Document.project_id)
                .where(doc_clause)
                .where(Document.project_id.isnot(None))
            )
            conditions.append(
                or_(
                    Remark.author_id == scope_user_id,
                    Remark.document_id.in_(accessible_docs),
                    Remark.project_id.in_(accessible_projects),
                )
            )

        if filters.project_id:
            conditions.append(Remark.project_id == filters.project_id)

        if filters.document_id:
            conditions.append(Remark.document_id == filters.document_id)

        if filters.status:
            conditions.append(Remark.status.in_(filters.status))

        if filters.priority:
            conditions.append(Remark.priority.in_(filters.priority))

        if filters.category:
            conditions.append(Remark.category.in_(filters.category))

        if filters.source:
            conditions.append(Remark.source.in_(filters.source))

        if filters.assignee_id:
            conditions.append(Remark.assignee_id == filters.assignee_id)

        if filters.author_id:
            conditions.append(Remark.author_id == filters.author_id)

        if filters.date_from:
            conditions.append(Remark.created_at >= filters.date_from)

        if filters.date_to:
            conditions.append(Remark.created_at <= filters.date_to)

        if filters.search_text:
            search_pattern = f"%{filters.search_text}%"
            conditions.append(
                or_(
                    Remark.title.ilike(search_pattern),
                    Remark.description.ilike(search_pattern),
                    Remark.location_ref.ilike(search_pattern),
                )
            )

        if filters.tag_ids:
            # Subquery for tags
            from sqlalchemy.orm import aliased

            tag_alias = aliased(RemarkTag)
            query = (
                query.join(remark_tag_links, Remark.id == remark_tag_links.c.remark_id)
                .join(tag_alias, tag_alias.id == remark_tag_links.c.tag_id)
                .where(tag_alias.id.in_(filters.tag_ids))
            )

        if conditions:
            query = query.where(and_(*conditions))

        # Sorting
        sort_column = getattr(Remark, filters.sort_by, Remark.priority)
        if filters.sort_order == "asc":
            query = query.order_by(sort_column.asc())
        else:
            query = query.order_by(sort_column.desc())

        # Total count
        total_result = await self.db.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = total_result.scalar() or 0

        # Pagination
        query = query.offset((filters.page - 1) * filters.page_size).limit(
            filters.page_size
        )
        result = await self.db.execute(query)
        remarks = result.scalars().all()

        # Обогащаем выборку именами авторов/исполнителей — RemarkListItem
        # валидируется из ORM напрямую, без этих атрибутов фронтенд
        # получает null и падает (канбан делает author_name.split(...)).
        if remarks:
            ids = [r.id for r in remarks]
            enriched_result = await self.db.execute(
                select(Remark)
                .where(Remark.id.in_(ids))
                .options(selectinload(Remark.author), selectinload(Remark.assignee))
            )
            by_id = {r.id: r for r in enriched_result.scalars().all()}
            for r in remarks:
                full = by_id.get(r.id)
                if not full:
                    continue
                r.author_name = (
                    (full.author.full_name or full.author.username)
                    if full.author
                    else f"Пользователь #{r.author_id}"
                )
                r.assignee_name = (
                    (full.assignee.full_name or full.assignee.username)
                    if full.assignee
                    else None
                )

        return list(remarks), total

    async def update_remark(
        self, remark_id: UUID, update_data: RemarkUpdate, updated_by: int
    ) -> Optional[Remark]:
        """Update remark with history tracking."""
        remark = await self.get_remark(remark_id)
        if not remark:
            return None

        update_dict = update_data.model_dump(exclude_unset=True)
        history_entry = None

        # Track status change
        if "status" in update_dict and update_dict["status"] != remark.status:
            history_entry = {
                "action": "status_change",
                "user_id": updated_by,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "old_status": getattr(remark.status, "value", remark.status),
                "new_status": getattr(
                    update_dict["status"], "value", update_dict["status"]
                ),
                "comment": update_dict.get("comment"),
            }

        # Track assignee change
        if (
            "assignee_id" in update_dict
            and update_dict["assignee_id"] != remark.assignee_id
        ):
            if not history_entry:
                history_entry = {
                    "action": "assignee_change",
                    "user_id": updated_by,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "old_value": str(remark.assignee_id),
                    "new_value": str(update_dict["assignee_id"]),
                    "comment": update_dict.get("comment"),
                }

        # Track priority change
        if "priority" in update_dict and update_dict["priority"] != remark.priority:
            if not history_entry:
                history_entry = {
                    "action": "priority_change",
                    "user_id": updated_by,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "old_value": getattr(remark.priority, "value", remark.priority),
                    "new_value": getattr(
                        update_dict["priority"], "value", update_dict["priority"]
                    ),
                    "comment": update_dict.get("comment"),
                }

        # Apply updates
        for key, value in update_dict.items():
            if key != "comment" and key != "tag_ids":
                setattr(remark, key, value)

        # Handle resolution
        if update_dict.get("status") == RemarkStatus.RESOLVED:
            remark.resolution = update_dict.get("resolution")
            remark.resolved_by = updated_by
            remark.resolved_at = datetime.now(timezone.utc)

            # Gamification: award XP for resolving a remark
            if remark.assignee_id:
                gamification = GamificationService(self.db)
                await gamification.award_event(
                    user_id=remark.assignee_id,
                    event_type="remark_resolved",
                    points=15,
                    xp=20,
                )

            # Auto-approve linked workflow
            await self._maybe_approve_workflow(remark, updated_by)

        # Handle rejection
        if update_dict.get("status") == RemarkStatus.REJECTED:
            await self._maybe_reject_workflow(remark, updated_by)

        # Add history entry
        # NB: in-place append() на JSONB-колонке не отслеживается SQLAlchemy —
        # запись не попадала в БД. Присваиваем новый список.
        if history_entry:
            remark.history = [*remark.history, history_entry]

        # Update tags
        if "tag_ids" in update_dict and update_dict["tag_ids"] is not None:
            remark.tags = []
            for tag_id in update_dict["tag_ids"]:
                tag = await self.db.get(RemarkTag, tag_id)
                if tag:
                    remark.tags.append(tag)

        try:
            await self.db.commit()
            await self.db.refresh(remark)
            await self.db.refresh(remark, ["tags"])
            return remark
        except SQLAlchemyError as e:
            await self.db.rollback()
            logger.error(f"Error updating remark: {e}")
            raise RemarkServiceError(f"Failed to update remark: {e}")

    async def _maybe_approve_workflow(self, remark: Remark, user_id: int) -> None:
        """Approve linked workflow when remark is resolved."""
        if not remark.workflow_instance_id:
            return

        workflow_service = WorkflowService(self.db)
        instance = await workflow_service.get_instance(remark.workflow_instance_id)
        if not instance:
            return

        from app.modules.workflow.models import WorkflowStatus

        if instance.status != WorkflowStatus.RUNNING:
            return

        # Find current active step
        if instance.current_step_id:
            from app.modules.workflow.schemas import ApprovalAction

            try:
                await workflow_service.approve_step(
                    instance.current_step_id,
                    user_id,
                    ApprovalAction(comment="Авто-утверждение: замечание решено"),
                )
                logger.info(
                    f"Workflow {instance.id} auto-approved for resolved remark {remark.id}"
                )
            except Exception as e:
                logger.error(f"Failed to auto-approve workflow {instance.id}: {e}")

    async def _maybe_reject_workflow(self, remark: Remark, user_id: int) -> None:
        """Reject linked workflow when remark is rejected."""
        if not remark.workflow_instance_id:
            return

        workflow_service = WorkflowService(self.db)
        instance = await workflow_service.get_instance(remark.workflow_instance_id)
        if not instance:
            return

        from app.modules.workflow.models import WorkflowStatus

        if instance.status != WorkflowStatus.RUNNING:
            return

        # Find current active step
        if instance.current_step_id:
            from app.modules.workflow.schemas import RejectionAction

            try:
                await workflow_service.reject_step(
                    instance.current_step_id,
                    user_id,
                    RejectionAction(
                        reason="Замечание отклонено", return_to_author=True
                    ),
                )
                logger.info(
                    f"Workflow {instance.id} auto-rejected for rejected remark {remark.id}"
                )
            except Exception as e:
                logger.error(f"Failed to auto-reject workflow {instance.id}: {e}")

    async def delete_remark(self, remark_id: UUID, deleted_by: int) -> bool:
        """Delete remark (hard delete)."""
        remark = await self.get_remark(remark_id)
        if not remark:
            return False

        try:
            await self.db.delete(remark)
            await self.db.commit()
            logger.info(f"Remark deleted: {remark_id}")
            return True
        except SQLAlchemyError as e:
            await self.db.rollback()
            logger.error(f"Error deleting remark: {e}")
            raise RemarkServiceError(f"Failed to delete remark: {e}")

    # ==================== Comment CRUD ====================

    async def add_comment(
        self,
        remark_id: UUID,
        comment_text: str,
        author_id: int,
        is_internal: bool = True,
    ) -> RemarkComment:
        """Add comment to remark."""
        comment = RemarkComment(
            remark_id=remark_id,
            author_id=author_id,
            text=comment_text,
            is_internal=is_internal,
        )

        self.db.add(comment)
        await self.db.commit()
        await self.db.refresh(comment)
        return comment

    async def delete_comment(
        self, remark_id: UUID, comment_id: int, deleted_by: int
    ) -> bool:
        """Delete comment (only author or admin)."""
        comment = await self.db.get(RemarkComment, comment_id)
        if not comment or comment.remark_id != remark_id:
            raise RemarkCommentNotFoundError("Comment not found")

        # Check permissions
        remark = await self.get_remark(remark_id)
        if not remark:
            return False

        # Admin or author can delete
        from app.modules.auth.models import User

        user = await self.db.get(User, deleted_by)
        is_admin = user.is_superuser if user else False
        if comment.author_id != deleted_by and not is_admin:
            raise RemarkServiceError("Only comment author or admin can delete")

        try:
            await self.db.delete(comment)
            await self.db.commit()
            return True
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise RemarkServiceError(f"Failed to delete comment: {e}")

    # ==================== Actions ====================

    async def perform_action(
        self, remark_id: UUID, action: RemarkAction, user_id: int
    ) -> Optional[Remark]:
        """Perform action on remark (assign, resolve, reject, etc.)."""
        remark = await self.get_remark(remark_id)
        if not remark:
            return None

        history_entry = {
            "action": action.action,
            "user_id": user_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "comment": action.comment,
            "metadata": action.payload,
        }

        if action.action == "assign":
            remark.assignee_id = action.payload.get("assignee_id")
            history_entry["old_value"] = str(remark.assignee_id)
            history_entry["new_value"] = str(remark.assignee_id)

        elif action.action == "resolve":
            remark.status = RemarkStatus.RESOLVED
            remark.resolution = action.payload.get("resolution")
            remark.resolved_by = user_id
            remark.resolved_at = datetime.now(timezone.utc)
            history_entry["old_status"] = getattr(remark.status, "value", remark.status)
            history_entry["new_status"] = RemarkStatus.RESOLVED.value
            await self._maybe_approve_workflow(remark, user_id)

        elif action.action == "reject":
            old_status = getattr(remark.status, "value", remark.status)
            remark.status = RemarkStatus.REJECTED
            history_entry["old_status"] = old_status
            history_entry["new_status"] = RemarkStatus.REJECTED.value
            await self._maybe_reject_workflow(remark, user_id)

        elif action.action == "defer":
            old_status = getattr(remark.status, "value", remark.status)
            remark.status = RemarkStatus.DEFERRED
            remark.due_date = action.payload.get("due_date")
            history_entry["old_status"] = old_status
            history_entry["new_status"] = RemarkStatus.DEFERRED.value

        elif action.action == "reopen":
            old_status = getattr(remark.status, "value", remark.status)
            remark.status = RemarkStatus.IN_PROGRESS
            history_entry["old_status"] = old_status
            history_entry["new_status"] = RemarkStatus.IN_PROGRESS.value

        elif action.action == "close":
            old_status = getattr(remark.status, "value", remark.status)
            remark.status = RemarkStatus.CLOSED
            history_entry["old_status"] = old_status
            history_entry["new_status"] = RemarkStatus.CLOSED.value

        elif action.action == "change_priority":
            old_priority = getattr(remark.priority, "value", remark.priority)
            remark.priority = RemarkPriority(action.payload.get("priority"))
            history_entry["old_value"] = old_priority
            history_entry["new_value"] = action.payload.get("priority")

        remark.history = [*remark.history, history_entry]

        try:
            await self.db.commit()
            await self.db.refresh(remark)
            return remark
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise RemarkServiceError(f"Failed to perform action: {e}")

    async def link_remarks(self, remark_id: UUID, related_id: UUID) -> bool:
        """Link two remarks (bidirectional)."""
        remark = await self.get_remark(remark_id)
        related = await self.get_remark(related_id)

        if not remark or not related:
            return False

        if related.id not in remark.related_remark_ids:
            remark.related_remark_ids.append(related.id)
        if remark.id not in related.related_remark_ids:
            related.related_remark_ids.append(remark.id)

        try:
            await self.db.commit()
            return True
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise RemarkServiceError(f"Failed to link remarks: {e}")

    # ==================== Statistics ====================

    async def get_statistics(
        self,
        project_id: Optional[int] = None,
        document_id: Optional[int] = None,
        assignee_id: Optional[int] = None,
        scope_user_id: Optional[int] = None,
    ) -> RemarkStatistics:
        """Get remarks statistics."""
        # Base query
        query = select(Remark)
        if project_id:
            query = query.where(Remark.project_id == project_id)
        if document_id:
            query = query.where(Remark.document_id == document_id)
        if scope_user_id is not None:
            from sqlalchemy import select as _select

            from app.modules.documents.crud import user_document_access_clause
            from app.modules.documents.models import Document

            doc_clause = user_document_access_clause(scope_user_id)
            accessible_docs = _select(Document.id).where(doc_clause)
            accessible_projects = (
                _select(Document.project_id)
                .where(doc_clause)
                .where(Document.project_id.isnot(None))
            )
            query = query.where(
                or_(
                    Remark.author_id == scope_user_id,
                    Remark.document_id.in_(accessible_docs),
                    Remark.project_id.in_(accessible_projects),
                )
            )

        result = await self.db.execute(query)
        remarks = result.scalars().all()

        # Calculate statistics
        by_status = {}
        by_priority = {}
        by_category = {}
        by_source = {}
        overdue_count = 0
        my_open_count = 0

        today = date.today()

        for remark in remarks:
            # By status (status is stored as string in the model)
            by_status[remark.status] = by_status.get(remark.status, 0) + 1

            # By priority (priority is stored as string in the model)
            by_priority[remark.priority] = by_priority.get(remark.priority, 0) + 1

            # By category (category is stored as string in the model)
            by_category[remark.category] = by_category.get(remark.category, 0) + 1

            # By source (source is stored as string in the model)
            by_source[remark.source] = by_source.get(remark.source, 0) + 1

            # Overdue (compare strings)
            if (
                remark.due_date
                and remark.due_date < str(today)
                and remark.status not in ["resolved", "closed"]
            ):
                overdue_count += 1

            # My open
            if (
                assignee_id
                and remark.assignee_id == assignee_id
                and remark.status in ["new", "in_progress"]
            ):
                my_open_count += 1

        # Average resolution time
        resolved_remarks = [r for r in remarks if r.resolved_at]
        avg_resolution_time = None
        if resolved_remarks:
            total_hours = 0
            for r in resolved_remarks:
                if r.created_at and r.resolved_at:
                    delta = r.resolved_at - r.created_at
                    total_hours += delta.total_seconds() / 3600
            avg_resolution_time = round(total_hours / len(resolved_remarks), 2)

        return RemarkStatistics(
            total=len(remarks),
            by_status=by_status,
            by_priority=by_priority,
            by_category=by_category,
            by_source=by_source,
            overdue_count=overdue_count,
            my_open_count=my_open_count,
            avg_resolution_time_hours=avg_resolution_time,
        )

    # ==================== Tag CRUD ====================

    async def create_tag(self, name: str, color: str, created_by: int) -> RemarkTag:
        """Create a new tag."""
        tag = RemarkTag(name=name, color=color)
        self.db.add(tag)
        await self.db.commit()
        await self.db.refresh(tag)
        return tag

    async def list_tags(self) -> List[RemarkTag]:
        """List all tags."""
        result = await self.db.execute(select(RemarkTag).order_by(RemarkTag.name))
        return result.scalars().all()

    async def delete_tag(self, tag_id: int) -> bool:
        """Delete tag."""
        tag = await self.db.get(RemarkTag, tag_id)
        if not tag:
            return False

        try:
            await self.db.delete(tag)
            await self.db.commit()
            return True
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise RemarkServiceError(f"Failed to delete tag: {e}")
