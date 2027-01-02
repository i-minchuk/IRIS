"""Direct unit tests for RemarkService with a mocked AsyncSession."""

from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from app.modules.auth.models import User
from app.modules.remarks.models import Remark, RemarkComment, RemarkTag
from app.modules.remarks.schemas import (
    RemarkAction,
    RemarkCreate,
    RemarkFilter,
    RemarkPriority,
    RemarkStatus,
    RemarkUpdate,
)
from app.modules.remarks.service import RemarkService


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


def _remark(remark_id=None, status=RemarkStatus.NEW, priority=RemarkPriority.MEDIUM, assignee_id=None):
    r = MagicMock()
    r.id = remark_id or uuid4()
    r.project_id = 1
    r.document_id = None
    r.revision_id = None
    r.workflow_step_id = None
    r.workflow_instance_id = None
    r.source = "manual"
    r.status = status
    r.priority = priority
    r.category = "other"
    r.title = "Test remark"
    r.description = "Description"
    r.location_ref = None
    r.process_task_id = None
    r.author_id = 1
    r.assignee_id = assignee_id
    r.due_date = None
    r.resolution = None
    r.resolved_by = None
    r.resolved_at = None
    r.parent_id = None
    r.related_remark_ids = []
    r.attachments = []
    r.history = []
    r.tags = []
    r.created_at = datetime.now(timezone.utc)
    r.updated_at = datetime.now(timezone.utc)
    # relationships
    r.project = None
    r.document = None
    r.author = _user(1)
    r.assignee = _user(2) if assignee_id else None
    r.resolved_by_user = None
    return r


def _tag(tag_id: int = 1):
    return RemarkTag(id=tag_id, name=f"tag{tag_id}", color="#CBD5E0")


def _patch_notify(monkeypatch):
    monkeypatch.setattr(
        "app.modules.gamification.repository.NotificationRepository.create_and_notify",
        AsyncMock(),
    )


def _patch_workflow(monkeypatch):
    mock_cls = MagicMock()
    mock_svc = MagicMock()
    mock_svc.create_instance = AsyncMock(return_value=MagicMock(id=10))
    mock_svc.get_instance = AsyncMock(return_value=MagicMock(id=10, current_step_id=5, status=MagicMock(value="running")))
    mock_svc.approve_step = AsyncMock()
    mock_svc.reject_step = AsyncMock()
    mock_cls.return_value = mock_svc
    monkeypatch.setattr("app.modules.workflow.service.WorkflowService", mock_cls)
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
    _patch_workflow(monkeypatch)
    return RemarkService(db), db


@pytest.mark.asyncio
async def test_create_remark_success(svc):
    s, db = svc
    data = RemarkCreate(title="T", description="D")
    remark = await s.create_remark(data, author_id=1)
    assert remark is not None
    # 1 вызов — само замечание, 2 — событие геймификации remark_created
    assert db.add.call_count == 2
    db.commit.assert_awaited()


@pytest.mark.asyncio
async def test_create_remark_with_tags(svc):
    s, db = svc
    tag = _tag(1)
    db.get.return_value = tag
    data = RemarkCreate(title="T", description="D", tag_ids=[1])
    remark = await s.create_remark(data, author_id=1)
    assert remark is not None


@pytest.mark.asyncio
async def test_get_remark(svc):
    s, db = svc
    remark = _remark()
    db.execute.return_value = _result(scalar_one_or_none=remark)
    got = await s.get_remark(remark.id)
    assert got is remark


@pytest.mark.asyncio
async def test_to_response(svc):
    s, db = svc
    remark = _remark()
    db.execute.side_effect = [
        _result(scalar_one_or_none=remark),
        _result(scalar=0),  # comments count
        _result(scalars=[]),  # history users
    ]
    resp = await s.to_response(remark)
    assert resp["id"] == remark.id


@pytest.mark.asyncio
async def test_list_remarks(svc):
    s, db = svc
    remark = _remark()
    db.execute.side_effect = [
        _result(scalar=1),
        _result(scalars=[remark]),
        _result(scalars=[]),  # обогащение авторами/исполнителями
    ]
    remarks, total = await s.list_remarks(RemarkFilter())
    assert total == 1
    assert remarks == [remark]


@pytest.mark.asyncio
async def test_update_remark_status(svc, monkeypatch):
    s, db = svc
    remark = _remark(status=RemarkStatus.NEW)
    db.execute.return_value = _result(scalar_one_or_none=remark)
    mock_gam = MagicMock()
    mock_gam.award_event = AsyncMock()
    monkeypatch.setattr("app.modules.gamification.service.GamificationService", MagicMock(return_value=mock_gam))
    updated = await s.update_remark(
        remark.id, RemarkUpdate(status=RemarkStatus.RESOLVED, resolution="fixed"), updated_by=1
    )
    assert updated is remark
    assert remark.status == RemarkStatus.RESOLVED


@pytest.mark.asyncio
async def test_update_remark_not_found(svc):
    s, db = svc
    db.execute.return_value = _result(scalar_one_or_none=None)
    assert await s.update_remark(uuid4(), RemarkUpdate(title="X"), 1) is None


@pytest.mark.asyncio
async def test_delete_remark_success(svc):
    s, db = svc
    remark = _remark()
    db.execute.return_value = _result(scalar_one_or_none=remark)
    assert await s.delete_remark(remark.id, 1) is True


@pytest.mark.asyncio
async def test_delete_remark_not_found(svc):
    s, db = svc
    db.execute.return_value = _result(scalar_one_or_none=None)
    assert await s.delete_remark(uuid4(), 1) is False


@pytest.mark.asyncio
async def test_add_comment(svc):
    s, db = svc
    comment = await s.add_comment(uuid4(), "text", 1)
    assert comment is not None
    db.add.assert_called_once()


@pytest.mark.asyncio
async def test_delete_comment_author(svc):
    s, db = svc
    comment = MagicMock(spec=RemarkComment)
    comment.id = 1
    comment.remark_id = uuid4()
    comment.author_id = 1
    db.get.return_value = comment
    remark = _remark()
    db.execute.return_value = _result(scalar_one_or_none=remark)
    user = _user(1)
    user.is_superuser = False
    db.get.side_effect = [comment, user]
    assert await s.delete_comment(comment.remark_id, comment.id, 1) is True


@pytest.mark.asyncio
async def test_perform_action_assign(svc):
    s, db = svc
    remark = _remark()
    db.execute.return_value = _result(scalar_one_or_none=remark)
    result = await s.perform_action(
        remark.id,
        RemarkAction(action="assign", payload={"assignee_id": 5}),
        user_id=1,
    )
    assert result is remark
    assert remark.assignee_id == 5


@pytest.mark.asyncio
async def test_perform_action_resolve(svc, monkeypatch):
    s, db = svc
    remark = _remark(status=RemarkStatus.IN_PROGRESS)
    db.execute.return_value = _result(scalar_one_or_none=remark)
    result = await s.perform_action(
        remark.id,
        RemarkAction(action="resolve", payload={"resolution": "done"}),
        user_id=1,
    )
    assert result is remark
    assert remark.status == RemarkStatus.RESOLVED


@pytest.mark.asyncio
async def test_perform_action_reject(svc):
    s, db = svc
    remark = _remark(status=RemarkStatus.IN_PROGRESS)
    db.execute.return_value = _result(scalar_one_or_none=remark)
    result = await s.perform_action(
        remark.id,
        RemarkAction(action="reject", payload={}),
        user_id=1,
    )
    assert result is remark
    assert remark.status == RemarkStatus.REJECTED


@pytest.mark.asyncio
async def test_perform_action_change_priority(svc):
    s, db = svc
    remark = _remark()
    db.execute.return_value = _result(scalar_one_or_none=remark)
    result = await s.perform_action(
        remark.id,
        RemarkAction(action="change_priority", payload={"priority": "high"}),
        user_id=1,
    )
    assert result is remark
    assert remark.priority == RemarkPriority.HIGH


@pytest.mark.asyncio
async def test_link_remarks(svc):
    s, db = svc
    r1 = _remark()
    r2 = _remark()
    db.execute.side_effect = [
        _result(scalar_one_or_none=r1),
        _result(scalar_one_or_none=r2),
    ]
    assert await s.link_remarks(r1.id, r2.id) is True
    assert r2.id in r1.related_remark_ids
    assert r1.id in r2.related_remark_ids


@pytest.mark.asyncio
async def test_get_statistics(svc):
    s, db = svc
    remark = _remark(status=RemarkStatus.NEW, priority=RemarkPriority.MEDIUM)
    remark.due_date = "2000-01-01"
    remark.created_at = datetime.now(timezone.utc)
    remark.resolved_at = None
    db.execute.return_value = _result(scalars=[remark])
    stats = await s.get_statistics()
    assert stats.total == 1


@pytest.mark.asyncio
async def test_tag_crud(svc):
    s, db = svc
    tag = _tag(1)
    db.refresh.return_value = None
    created = await s.create_tag("name", "#AABBCC", 1)
    assert created is not None

    db.execute.return_value = _result(scalars=[tag])
    assert await s.list_tags() == [tag]

    db.get.return_value = tag
    assert await s.delete_tag(1) is True
    db.get.return_value = None
    assert await s.delete_tag(99) is False
