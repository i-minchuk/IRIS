"""Task service with production synchronization logic."""

from datetime import datetime, timezone
from typing import Optional, Sequence

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.enums import (
    DocumentStatus,
    OperationStatus,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from app.modules.documents.models import Document
from app.modules.gamification.service import GamificationService
from app.modules.operations.models import Operation
from app.modules.routes.models import Route
from app.modules.tasks.dto import (
    TaskCreate,
    TaskFilters,
    TaskResponse,
    TaskStatistics,
    TaskStatusUpdate,
    TaskUpdate,
)
from app.modules.tasks.models import Task
from app.modules.time_tracking.models import TimeSession


def _ensure_aware(dt: Optional[datetime]) -> Optional[datetime]:
    """Привести datetime к timezone-aware (SQLite возвращает naive)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class TaskService:
    """Task service with production synchronization."""

    # In-memory TTL cache for statistics (seconds)
    _STATS_CACHE_TTL = 30
    _stats_cache: dict = {}

    def __init__(self, db: AsyncSession):
        self.db = db

    def _task_query_with_relations(self):
        """Base query that eagerly loads all related entities."""
        return select(Task).options(
            joinedload(Task.assignee),
            joinedload(Task.creator),
            joinedload(Task.project),
            joinedload(Task.operation),
            joinedload(Task.document),
            joinedload(Task.work_center),
        )

    async def create_task(self, task_in: TaskCreate, creator_id: int) -> Task:
        """Create a new task."""
        db_task = Task(
            **task_in.model_dump(exclude_unset=True),
            creator_id=creator_id,
        )
        self.db.add(db_task)
        await self.db.commit()
        await self.db.refresh(db_task)
        # Reload with relations so task_to_response can populate names
        task = await self.get_task(db_task.id)
        await self._notify_assignee(task, creator_id)
        return task

    async def _notify_assignee(self, task: Task, actor_id: int) -> None:
        """Уведомление исполнителя о назначении задачи (in-app + email + telegram)."""
        if not task or not task.assignee_id or task.assignee_id == actor_id:
            return
        assignee = task.assignee
        if assignee is None:
            return
        from app.modules.gamification.repository import NotificationRepository

        due = f" Срок: {task.due_date.strftime('%d.%m.%Y')}." if task.due_date else ""
        await NotificationRepository(self.db).create_and_notify(
            user_id=assignee.id,
            type="task_assigned",
            title=f"Новая задача: {task.title}",
            message=f"Вам назначена задача «{task.title}».{due}",
            user_email=assignee.email,
            email_notifications_enabled=assignee.email_notifications_enabled,
            telegram_chat_id=assignee.telegram_chat_id,
            meta={"link": "/portfolio?tab=projects", "task_id": task.id},
        )

    async def get_task(self, task_id: int) -> Optional[Task]:
        """Get task by ID with related entities loaded."""
        result = await self.db.execute(
            self._task_query_with_relations().where(Task.id == task_id)
        )
        return result.scalar_one_or_none()

    async def get_tasks(
        self, filters: TaskFilters, limit: int = 100, offset: int = 0
    ) -> tuple[Sequence[Task], int]:
        """Get tasks with filters."""
        query = self._task_query_with_relations()

        # Apply filters
        if filters.project_id:
            query = query.where(Task.project_id == filters.project_id)
        if filters.assignee_id:
            query = query.where(Task.assignee_id == filters.assignee_id)
        if filters.status:
            query = query.where(Task.status == filters.status)
        if filters.type:
            query = query.where(Task.type == filters.type)
        if filters.priority:
            query = query.where(Task.priority == filters.priority)
        if filters.work_center_id:
            query = query.where(Task.work_center_id == filters.work_center_id)
        if filters.due_date_from:
            query = query.where(Task.due_date >= filters.due_date_from)
        if filters.due_date_to:
            query = query.where(Task.due_date <= filters.due_date_to)
        if filters.overdue_only:
            now = datetime.now(timezone.utc)
            query = query.where(
                and_(
                    Task.due_date < now,
                    Task.status.notin_([TaskStatus.DONE, TaskStatus.CANCELLED]),
                )
            )
        if filters.search:
            search_pattern = f"%{filters.search}%"
            query = query.where(
                or_(
                    Task.title.ilike(search_pattern),
                    Task.description.ilike(search_pattern),
                )
            )

        # Get total count
        count_result = await self.db.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = count_result.scalar() or 0

        # Apply pagination
        query = (
            query.order_by(Task.due_date.nulls_last(), Task.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.db.execute(query)
        tasks = result.scalars().all()

        return tasks, total

    async def update_task(
        self, task_id: int, task_in: TaskUpdate, current_user_id: int
    ) -> Optional[Task]:
        """Update task with production synchronization."""
        task = await self.get_task(task_id)
        if not task:
            return None

        # Get old status for sync logic
        old_status = task.status
        old_assignee_id = task.assignee_id

        # Update fields
        update_data = task_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(task, field, value)

        # Handle status change synchronization
        if "status" in update_data and update_data["status"] != old_status:
            await self._sync_on_status_change(task, old_status, update_data["status"])

        task.updated_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(task)
        # Re-fetch with relations so response includes names
        updated = await self.get_task(task_id)
        # Уведомляем нового исполнителя о передаче задачи
        if (
            updated
            and "assignee_id" in update_data
            and updated.assignee_id
            and updated.assignee_id != old_assignee_id
            and updated.assignee_id != current_user_id
        ):
            await self._notify_assignee(updated, current_user_id)
        return updated

    async def update_task_status(
        self,
        task_id: int,
        status_in: TaskStatusUpdate,
        user_id: Optional[int] = None,
    ) -> Optional[Task]:
        """Update task status with sync to production tables and time tracking."""
        task = await self.get_task(task_id)
        if not task:
            return None

        old_status = task.status
        new_status = status_in.status
        now = datetime.now(timezone.utc)

        # Update task
        task.status = new_status
        if status_in.percent_complete is not None:
            task.percent_complete = status_in.percent_complete
        task.updated_at = now

        # Auto-start time tracking when task becomes in_progress
        if (
            new_status == TaskStatus.IN_PROGRESS
            and old_status != TaskStatus.IN_PROGRESS
        ):
            if not task.started_at:
                task.started_at = now
            await self._start_time_session_for_task(
                task, user_id or task.assignee_id, now
            )

        # Auto-stop time tracking when task is done or cancelled
        if (
            new_status in (TaskStatus.DONE, TaskStatus.CANCELLED)
            and old_status == TaskStatus.IN_PROGRESS
        ):
            await self._stop_time_session_for_task(
                task, user_id or task.assignee_id, now
            )

        # Sync with production tables
        await self._sync_on_status_change(task, old_status, new_status)

        await self.db.commit()
        await self.db.refresh(task)
        # Re-fetch with relations so response includes names
        return await self.get_task(task_id)

    async def _start_time_session_for_task(
        self,
        task: Task,
        user_id: Optional[int],
        now: datetime,
    ) -> None:
        """Create an active time session for the task if none exists."""
        if not user_id:
            return
        result = await self.db.execute(
            select(TimeSession).where(
                TimeSession.task_id == task.id,
                TimeSession.user_id == user_id,
                TimeSession.ended_at.is_(None),
            )
        )
        if result.scalar_one_or_none():
            return
        session = TimeSession(
            user_id=user_id,
            task_id=task.id,
            project_id=task.project_id,
            document_id=task.document_id,
            started_at=now,
        )
        self.db.add(session)

    async def _stop_time_session_for_task(
        self,
        task: Task,
        user_id: Optional[int],
        now: datetime,
    ) -> None:
        """Close the active time session for the task and update actual_hours."""
        if not user_id:
            # Try to stop any active session for this task
            result = await self.db.execute(
                select(TimeSession)
                .where(
                    TimeSession.task_id == task.id,
                    TimeSession.ended_at.is_(None),
                )
                .order_by(TimeSession.started_at.desc())
            )
        else:
            result = await self.db.execute(
                select(TimeSession)
                .where(
                    TimeSession.task_id == task.id,
                    TimeSession.user_id == user_id,
                    TimeSession.ended_at.is_(None),
                )
                .order_by(TimeSession.started_at.desc())
            )
        session = result.scalar_one_or_none()
        if not session or not session.started_at:
            return
        session.ended_at = now
        started = _ensure_aware(session.started_at)
        session.total_duration = (
            int((session.ended_at - started).total_seconds()) if started else 0
        )
        session.active_time = session.total_duration
        duration_hours = session.total_duration / 3600.0
        if task.actual_hours:
            task.actual_hours += duration_hours
        else:
            task.actual_hours = duration_hours

    async def delete_task(self, task_id: int) -> bool:
        """Delete a task."""
        task = await self.get_task(task_id)
        if not task:
            return False

        await self.db.delete(task)
        await self.db.commit()
        return True

    async def start_task(self, task_id: int, user_id: int) -> Optional[Task]:
        """Start a task: set status to in_progress and create a time session."""
        task = await self.get_task(task_id)
        if not task:
            return None

        now = datetime.now(timezone.utc)

        # Update task status
        if task.status != TaskStatus.IN_PROGRESS:
            old_status = task.status
            task.status = TaskStatus.IN_PROGRESS
            if not task.started_at:
                task.started_at = now
            task.updated_at = now
            await self._sync_on_status_change(task, old_status, TaskStatus.IN_PROGRESS)

        # Create time session
        session = TimeSession(
            user_id=user_id,
            task_id=task_id,
            project_id=task.project_id,
            started_at=now,
        )
        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(task)
        return await self.get_task(task_id)

    async def stop_task(self, task_id: int, user_id: int) -> Optional[Task]:
        """Stop a task: close the active time session and update actual_hours."""
        task = await self.get_task(task_id)
        if not task:
            return None

        now = datetime.now(timezone.utc)

        # Find active session for this task and user
        result = await self.db.execute(
            select(TimeSession)
            .where(
                TimeSession.task_id == task_id,
                TimeSession.user_id == user_id,
                TimeSession.ended_at.is_(None),
            )
            .order_by(TimeSession.started_at.desc())
        )
        session = result.scalar_one_or_none()
        if not session:
            return None

        session.ended_at = now
        started = _ensure_aware(session.started_at)
        session.total_duration = (
            int((session.ended_at - started).total_seconds()) if started else 0
        )
        session.active_time = session.total_duration

        # Update task actual_hours
        duration_hours = session.total_duration / 3600.0
        if task.actual_hours:
            task.actual_hours += duration_hours
        else:
            task.actual_hours = duration_hours
        task.updated_at = now

        await self.db.commit()
        await self.db.refresh(task)
        return await self.get_task(task_id)

    async def get_task_total_time(self, task_id: int) -> int:
        """Get total time spent on a task in seconds."""
        result = await self.db.execute(
            select(func.sum(TimeSession.total_duration)).where(
                TimeSession.task_id == task_id, TimeSession.ended_at.isnot(None)
            )
        )
        total = result.scalar()
        return int(total) if total else 0

    async def _sync_on_status_change(
        self, task: Task, old_status: TaskStatus, new_status: TaskStatus
    ):
        """Synchronize task status change with production tables (operations, documents, projects).

        Business rules:
        1. production task in_progress -> operation.in_progress, set actual_start
        2. production task done -> operation.completed, set actual_finish, update project.forecast_finish
        3. document task overdue -> document.overdue
        4. Cancelled task -> rollback operation/document status if needed
        """
        now = datetime.now(timezone.utc)

        # Rule 1: Production task -> Operation sync
        if task.type == TaskType.PRODUCTION and task.operation_id:
            result = await self.db.execute(
                select(Operation).where(Operation.id == task.operation_id)
            )
            operation = result.scalar_one_or_none()
            if operation:
                if (
                    new_status == TaskStatus.IN_PROGRESS
                    and old_status != TaskStatus.IN_PROGRESS
                ):
                    # Start operation
                    operation.status = OperationStatus.IN_PROGRESS
                    if not operation.actual_start:
                        operation.actual_start = now
                    if not task.started_at:
                        task.started_at = now

                elif new_status == TaskStatus.DONE and old_status != TaskStatus.DONE:
                    # Complete operation
                    operation.status = OperationStatus.COMPLETED
                    if not operation.actual_finish:
                        operation.actual_finish = now
                    if not task.completed_at:
                        task.completed_at = now

                    # Update project forecast if this is a critical path operation
                    await self._update_project_forecast(operation)

                    # Gamification: award XP for completing production task
                    if task.assignee_id:
                        gamification = GamificationService(self.db)
                        await gamification.award_event(
                            user_id=task.assignee_id,
                            event_type="task_completed",
                            points=10,
                            xp=15,
                        )

                elif (
                    new_status == TaskStatus.CANCELLED
                    and old_status != TaskStatus.CANCELLED
                ):
                    # Cancel operation
                    operation.status = OperationStatus.CANCELLED

        # Rule 2: Document task -> Document sync
        elif task.type == TaskType.DOCUMENT and task.document_id:
            result = await self.db.execute(
                select(Document).where(Document.id == task.document_id)
            )
            document = result.scalar_one_or_none()
            if document:
                if new_status == TaskStatus.DONE and old_status != TaskStatus.DONE:
                    # Mark document as ready
                    if not document.actual_ready:
                        document.actual_ready = now

                    # Gamification: award XP for completing document task
                    if task.assignee_id:
                        gamification = GamificationService(self.db)
                        await gamification.award_event(
                            user_id=task.assignee_id,
                            event_type="document_task_completed",
                            points=15,
                            xp=20,
                        )

                elif (
                    new_status == TaskStatus.ON_HOLD
                    and old_status != TaskStatus.ON_HOLD
                ):
                    # Pause document work
                    pass

                # Check for overdue (applies to any document task)
                task_due_date = _ensure_aware(task.due_date)
                if (
                    task_due_date
                    and task_due_date < now
                    and new_status != TaskStatus.DONE
                ):
                    document.status = DocumentStatus.OVERDUE

        # Rule 3: Approval/Review task -> Document workflow sync
        elif task.type in [TaskType.APPROVAL, TaskType.REVIEW] and task.document_id:
            result = await self.db.execute(
                select(Document).where(Document.id == task.document_id)
            )
            document = result.scalar_one_or_none()
            if document:
                if new_status == TaskStatus.DONE and old_status != TaskStatus.DONE:
                    # Update document approval status
                    if task.type == TaskType.APPROVAL:
                        # Could update document.approved_at, etc.
                        pass
                    elif task.type == TaskType.REVIEW:
                        # Could update document.reviewed_at, etc.
                        pass

                    # Gamification: award XP for approval/review completion
                    if task.assignee_id:
                        gamification = GamificationService(self.db)
                        await gamification.award_event(
                            user_id=task.assignee_id,
                            event_type="approval_completed",
                            points=20,
                            xp=25,
                        )

    async def _update_project_forecast(self, operation: Operation):
        """Update project forecast finish based on operation completion."""
        if not operation.route_id:
            return

        # Load route with project relationship
        result = await self.db.execute(
            select(Route).where(Route.id == operation.route_id)
        )
        route = result.scalar_one_or_none()
        if not route:
            return

        project = route.project
        if not project:
            return

        # Check if this is the last operation
        result = await self.db.execute(
            select(Operation)
            .where(Operation.route_id == operation.route_id)
            .order_by(Operation.sequence.desc())
            .limit(1)
        )
        route_operations = result.scalar_one_or_none()

        if route_operations and route_operations.id == operation.id:
            # This is the last operation, update project forecast
            if operation.actual_finish and (
                not project.forecast_finish
                or project.forecast_finish > operation.actual_finish
            ):
                project.forecast_finish = operation.actual_finish
                self.db.add(project)

    async def get_statistics(self, project_id: Optional[int] = None) -> TaskStatistics:
        """Get task statistics for dashboard."""
        cache_key = f"stats:{project_id or 'all'}"
        cached = self._stats_cache.get(cache_key)
        if cached:
            result, expires_at = cached
            if datetime.now(timezone.utc).timestamp() < expires_at:
                return result

        base_query = select(Task)
        if project_id:
            base_query = base_query.where(Task.project_id == project_id)

        # Total
        total_result = await self.db.execute(
            select(func.count()).select_from(base_query.subquery())
        )
        total = total_result.scalar() or 0

        # By status
        by_status = {}
        for status in TaskStatus:
            count_result = await self.db.execute(
                select(func.count())
                .select_from(base_query.subquery())
                .where(Task.status == status)
            )
            count = count_result.scalar() or 0
            if count > 0:
                by_status[status.value] = count

        # By priority
        by_priority = {}
        for priority in TaskPriority:
            count_result = await self.db.execute(
                select(func.count())
                .select_from(base_query.subquery())
                .where(Task.priority == priority)
            )
            count = count_result.scalar() or 0
            if count > 0:
                by_priority[priority.value] = count

        # By type
        by_type = {}
        for task_type in TaskType:
            count_result = await self.db.execute(
                select(func.count())
                .select_from(base_query.subquery())
                .where(Task.type == task_type)
            )
            count = count_result.scalar() or 0
            if count > 0:
                by_type[task_type.value] = count

        # Overdue
        now = datetime.now(timezone.utc)
        overdue_result = await self.db.execute(
            select(func.count())
            .select_from(base_query.subquery())
            .where(
                and_(
                    Task.due_date < now,
                    Task.status.notin_([TaskStatus.DONE, TaskStatus.CANCELLED]),
                )
            )
        )
        overdue_count = overdue_result.scalar() or 0
        overdue_percentage = (overdue_count / total * 100) if total > 0 else 0.0

        # Assignee load
        assignee_result = await self.db.execute(
            select(
                Task.assignee_id,
                func.count(Task.id).label("task_count"),
                func.sum(
                    case(
                        (
                            and_(
                                Task.due_date < now,
                                Task.status.notin_(
                                    [TaskStatus.DONE, TaskStatus.CANCELLED]
                                ),
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ).label("overdue_count"),
            )
            .select_from(base_query.subquery())
            .where(Task.assignee_id.isnot(None))
            .group_by(Task.assignee_id)
        )

        assignee_load = []
        for row in assignee_result.all():
            assignee_id, task_count, overdue_count_assignee = row
            if assignee_id:
                assignee_load.append(
                    {
                        "assignee_id": assignee_id,
                        "task_count": task_count,
                        "overdue_count": overdue_count_assignee,
                    }
                )

        result = TaskStatistics(
            total=total,
            by_status=by_status,
            by_priority=by_priority,
            by_type=by_type,
            overdue_count=overdue_count,
            overdue_percentage=overdue_percentage,
            assignee_load=assignee_load,
        )
        expires_at = datetime.now(timezone.utc).timestamp() + self._STATS_CACHE_TTL
        self._stats_cache[cache_key] = (result, expires_at)
        return result

    def task_to_response(self, task: Task) -> TaskResponse:
        """Convert task model to response DTO."""
        # Calculate overdue days
        overdue_days = None
        task_due_date = _ensure_aware(task.due_date)
        if task_due_date and task.status not in [TaskStatus.DONE, TaskStatus.CANCELLED]:
            now = datetime.now(timezone.utc)
            if task_due_date < now:
                overdue_days = (now - task_due_date).days

        return TaskResponse(
            id=task.id,
            title=task.title,
            description=task.description,
            type=task.type,
            status=task.status,
            priority=task.priority,
            due_date=task.due_date,
            started_at=task.started_at,
            completed_at=task.completed_at,
            assignee_id=task.assignee_id,
            creator_id=task.creator_id,
            project_id=task.project_id,
            route_id=task.route_id,
            operation_id=task.operation_id,
            document_id=task.document_id,
            work_center_id=task.work_center_id,
            estimated_hours=task.estimated_hours,
            actual_hours=task.actual_hours,
            percent_complete=task.percent_complete,
            metadata=task.task_data,
            created_at=task.created_at,
            updated_at=task.updated_at,
            # Related entity info (populated via joinedload)
            assignee_name=task.assignee.full_name if task.assignee else None,
            creator_name=task.creator.full_name if task.creator else None,
            project_code=task.project.code if task.project else None,
            project_name=task.project.name if task.project else None,
            operation_code=task.operation.code if task.operation else None,
            operation_name=task.operation.name if task.operation else None,
            document_number=task.document.number if task.document else None,
            work_center_name=task.work_center.name if task.work_center else None,
            overdue_days=overdue_days,
        )
