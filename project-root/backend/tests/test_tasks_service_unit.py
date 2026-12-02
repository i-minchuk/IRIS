"""Direct unit tests for TaskService with a mocked AsyncSession."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.enums import OperationStatus, TaskPriority, TaskStatus, TaskType
from app.modules.auth.models import User
from app.modules.operations.models import Operation
from app.modules.tasks.dto import (
    TaskCreate,
    TaskFilters,
    TaskStatusUpdate,
    TaskUpdate,
)
from app.modules.tasks.models import Task
from app.modules.tasks.service import TaskService
from app.modules.time_tracking.models import TimeSession


def _result(
    scalar_one_or_none=None,
    scalars=None,
    scalar=0,
    all_data=None,
):
    r = MagicMock()
    r.scalar_one_or_none.return_value = scalar_one_or_none
    r.scalar_one.return_value = (
        scalar_one_or_none if scalar_one_or_none is not None else scalar
    )
    r.scalar.return_value = scalar
    r.scalars.return_value.all.return_value = scalars or []
    r.all.return_value = all_data or []
    return r


def _user(user_id: int = 1):
    return User(
        id=user_id,
        email=f"{user_id}@test.com",
        username=f"user{user_id}",
        hashed_password="test",
        full_name=f"User {user_id}",
        role="engineer",
        is_active=True,
        is_superuser=False,
        email_notifications_enabled=False,
    )


def _task(task_id: int = 1, status=TaskStatus.NEW, task_type=TaskType.PRODUCTION, assignee_id=None, operation_id=None, document_id=None):
    t = MagicMock()
    t.id = task_id
    t.title = "Task"
    t.description = "Desc"
    t.type = task_type
    t.status = status
    t.priority = TaskPriority.NORMAL
    t.due_date = None
    t.started_at = None
    t.completed_at = None
    t.assignee_id = assignee_id
    t.creator_id = 1
    t.project_id = 1
    t.route_id = None
    t.operation_id = operation_id
    t.document_id = document_id
    t.work_center_id = None
    t.estimated_hours = None
    t.actual_hours = None
    t.percent_complete = 0
    t.task_data = {}
    t.created_at = datetime.now(timezone.utc)
    t.updated_at = datetime.now(timezone.utc)
    # relations
    t.assignee = _user(assignee_id) if assignee_id else None
    t.creator = _user(1)
    t.project = None
    t.operation = None
    t.document = None
    t.work_center = None
    return t


def _operation(operation_id: int = 1):
    op = MagicMock(spec=Operation)
    op.id = operation_id
    op.route_id = 1
    op.status = OperationStatus.NOT_STARTED
    op.actual_start = None
    op.actual_finish = None
    op.sequence = 1
    return op


def _patch_notify(monkeypatch):
    monkeypatch.setattr(
        "app.modules.gamification.repository.NotificationRepository.create_and_notify",
        AsyncMock(),
    )


def _patch_gamification(monkeypatch):
    mock_cls = MagicMock()
    mock_svc = MagicMock()
    mock_svc.award_event = AsyncMock()
    mock_cls.return_value = mock_svc
    monkeypatch.setattr("app.modules.gamification.service.GamificationService", mock_cls)
    return mock_svc


@pytest.fixture
def svc(monkeypatch):
    db = AsyncMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    db.delete = AsyncMock()
    db.execute = AsyncMock()
    db.get = AsyncMock(return_value=None)
    _patch_notify(monkeypatch)
    _patch_gamification(monkeypatch)
    return TaskService(db), db


@pytest.mark.asyncio
async def test_create_task(svc):
    s, db = svc
    task_in = TaskCreate(title="T", assignee_id=2)
    new_task = _task(assignee_id=2)
    db.execute.return_value = _result(scalar_one_or_none=new_task)
    task = await s.create_task(task_in, creator_id=1)
    assert task is new_task


@pytest.mark.asyncio
async def test_get_task(svc):
    s, db = svc
    task = _task()
    db.execute.return_value = _result(scalar_one_or_none=task)
    assert await s.get_task(1) is task


@pytest.mark.asyncio
async def test_get_tasks(svc):
    s, db = svc
    task = _task()
    db.execute.side_effect = [
        _result(scalar=1),
        _result(scalars=[task]),
    ]
    tasks, total = await s.get_tasks(TaskFilters())
    assert total == 1
    assert tasks == [task]


@pytest.mark.asyncio
async def test_update_task_status(svc):
    s, db = svc
    task = _task(status=TaskStatus.NEW, operation_id=1)
    operation = _operation()
    db.execute.side_effect = [
        _result(scalar_one_or_none=task),  # get_task
        _result(scalar_one_or_none=operation),  # operation lookup
        _result(scalar_one_or_none=None),  # project route for forecast
        _result(scalar_one_or_none=task),  # get_task after refresh
    ]
    updated = await s.update_task_status(1, TaskStatusUpdate(status=TaskStatus.DONE))
    assert updated is task
    assert operation.status == OperationStatus.COMPLETED


@pytest.mark.asyncio
async def test_update_task_status_cancelled(svc):
    s, db = svc
    task = _task(status=TaskStatus.IN_PROGRESS, operation_id=1)
    operation = _operation()
    operation.status = OperationStatus.IN_PROGRESS
    session = MagicMock(spec=TimeSession)
    session.started_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db.execute.side_effect = [
        _result(scalar_one_or_none=task),
        _result(scalar_one_or_none=session),  # active time session
        _result(scalar_one_or_none=operation),
        _result(scalar_one_or_none=task),
    ]
    updated = await s.update_task_status(1, TaskStatusUpdate(status=TaskStatus.CANCELLED))
    assert updated is task
    assert operation.status == OperationStatus.CANCELLED


@pytest.mark.asyncio
async def test_update_task_status_document_done(svc):
    s, db = svc
    from unittest.mock import MagicMock
    task = _task(status=TaskStatus.NEW, task_type=TaskType.DOCUMENT, document_id=1)
    doc = MagicMock()
    doc.actual_ready = None
    db.execute.side_effect = [
        _result(scalar_one_or_none=task),
        _result(scalar_one_or_none=doc),
        _result(scalar_one_or_none=task),
    ]
    updated = await s.update_task_status(1, TaskStatusUpdate(status=TaskStatus.DONE))
    assert updated is task
    assert doc.actual_ready is not None


@pytest.mark.asyncio
async def test_get_tasks_overdue_only(svc):
    s, db = svc
    task = _task()
    db.execute.side_effect = [
        _result(scalar=1),
        _result(scalars=[task]),
    ]
    tasks, total = await s.get_tasks(TaskFilters(overdue_only=True))
    assert total == 1


@pytest.mark.asyncio
async def test_get_tasks_search(svc):
    s, db = svc
    task = _task()
    db.execute.side_effect = [
        _result(scalar=1),
        _result(scalars=[task]),
    ]
    tasks, total = await s.get_tasks(TaskFilters(search="query"))
    assert total == 1


@pytest.mark.asyncio
async def test_stop_task_no_session(svc):
    s, db = svc
    task = _task(status=TaskStatus.IN_PROGRESS)
    db.execute.side_effect = [
        _result(scalar_one_or_none=task),
        _result(scalar_one_or_none=None),
    ]
    result = await s.stop_task(1, user_id=1)
    assert result is None


@pytest.mark.asyncio
async def test_get_statistics_cache_hit(svc):
    s, db = svc
    cached_stats = MagicMock(total=42)
    TaskService._stats_cache["stats:all"] = (cached_stats, datetime.now(timezone.utc).timestamp() + 60)
    stats = await s.get_statistics()
    assert stats.total == 42


@pytest.mark.asyncio
async def test_update_task_assignee(svc):
    s, db = svc
    task = _task(assignee_id=1)
    updated_task = _task(assignee_id=2)
    db.execute.side_effect = [
        _result(scalar_one_or_none=task),
        _result(scalar_one_or_none=updated_task),
    ]
    result = await s.update_task(1, TaskUpdate(assignee_id=2), current_user_id=1)
    assert result is updated_task


@pytest.mark.asyncio
async def test_start_task(svc):
    s, db = svc
    task = _task(status=TaskStatus.NEW, operation_id=1)
    operation = _operation()
    db.execute.side_effect = [
        _result(scalar_one_or_none=task),  # get_task
        _result(scalar_one_or_none=operation),  # operation lookup
        _result(scalar_one_or_none=task),  # get_task after commit
    ]
    result = await s.start_task(1, user_id=1)
    assert result is task
    assert task.status == TaskStatus.IN_PROGRESS


@pytest.mark.asyncio
async def test_stop_task(svc):
    s, db = svc
    task = _task(status=TaskStatus.IN_PROGRESS)
    session = MagicMock(spec=TimeSession)
    session.started_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db.execute.side_effect = [
        _result(scalar_one_or_none=task),
        _result(scalar_one_or_none=session),
        _result(scalar_one_or_none=task),
    ]
    result = await s.stop_task(1, user_id=1)
    assert result is task


@pytest.mark.asyncio
async def test_delete_task(svc):
    s, db = svc
    task = _task()
    db.execute.return_value = _result(scalar_one_or_none=task)
    assert await s.delete_task(1) is True


@pytest.mark.asyncio
async def test_delete_task_not_found(svc):
    s, db = svc
    db.execute.return_value = _result(scalar_one_or_none=None)
    assert await s.delete_task(99) is False


@pytest.mark.asyncio
async def test_get_task_total_time(svc):
    s, db = svc
    db.execute.return_value = _result(scalar=3600)
    assert await s.get_task_total_time(1) == 3600


@pytest.mark.asyncio
async def test_get_statistics(svc):
    s, db = svc
    TaskService._stats_cache.clear()
    db.execute.side_effect = [
        _result(scalar=5),  # total
        # by_status (7)
        _result(scalar=2),
        _result(scalar=1),
        _result(scalar=0),
        _result(scalar=1),
        _result(scalar=0),
        _result(scalar=1),
        _result(scalar=0),
        # by_priority (4)
        _result(scalar=1),
        _result(scalar=3),
        _result(scalar=1),
        _result(scalar=0),
        # by_type (8)
        _result(scalar=5),
        _result(scalar=0),
        _result(scalar=0),
        _result(scalar=0),
        _result(scalar=0),
        _result(scalar=0),
        _result(scalar=0),
        _result(scalar=0),
        # overdue
        _result(scalar=1),
        # assignee load
        _result(all_data=[(2, 3, 0)]),
    ]
    stats = await s.get_statistics()
    assert stats.total == 5


@pytest.mark.asyncio
async def test_task_to_response():
    db = AsyncMock()
    s = TaskService(db)
    task = _task()
    resp = s.task_to_response(task)
    assert resp.id == task.id
