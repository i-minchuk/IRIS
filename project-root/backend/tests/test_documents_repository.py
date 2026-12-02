"""Tests for app.modules.documents.repository."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.modules.documents.models import Document
from app.modules.documents.repository import (
    ActionTaskStatusRepository,
    ApprovalWorkflowRepository,
    DelegationRepository,
    DocumentRepository,
    RevisionRepository,
)


def _mock_result(items=None, scalar=None, unique_scalar=None):
    result = MagicMock()
    result.scalars.return_value.all.return_value = items or []
    result.scalar_one_or_none.return_value = scalar
    result.scalar_one.return_value = scalar
    result.unique.return_value = result
    return result


@pytest.fixture
def db():
    return AsyncMock()


@pytest.mark.asyncio
async def test_document_repository_get_by_id(db):
    doc = MagicMock()
    db.execute.return_value = _mock_result(scalar=doc)
    repo = DocumentRepository(db)
    result = await repo.get_by_id(1)
    assert result == doc


@pytest.mark.asyncio
async def test_document_repository_get_by_project(db):
    doc = MagicMock()
    db.execute.return_value = _mock_result(items=[doc])
    repo = DocumentRepository(db)
    result = await repo.get_by_project(1, section_id=2)
    assert result == [doc]


@pytest.mark.asyncio
async def test_document_repository_create(db):
    repo = DocumentRepository(db)
    with patch("app.modules.documents.repository.Document") as mock_cls:
        mock_doc = MagicMock()
        mock_cls.return_value = mock_doc
        result = await repo.create({"name": "Test"})
    assert result == mock_doc
    db.add.assert_called_once_with(mock_doc)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_document_repository_update(db):
    doc = MagicMock()
    doc.name = "Old"
    repo = DocumentRepository(db)
    result = await repo.update(doc, {"name": "New"})
    assert result.name == "New"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_document_repository_delete(db):
    doc = MagicMock()
    repo = DocumentRepository(db)
    result = await repo.delete(doc)
    assert result is True
    db.delete.assert_awaited_once_with(doc)


@pytest.mark.asyncio
async def test_document_repository_soft_delete(db):
    doc = MagicMock()
    repo = DocumentRepository(db)
    result = await repo.soft_delete(doc, user_id=1, reason="test")
    assert doc.is_deleted is True
    assert doc.deleted_by_id == 1


@pytest.mark.asyncio
async def test_document_repository_restore(db):
    doc = MagicMock()
    repo = DocumentRepository(db)
    result = await repo.restore(doc)
    assert doc.is_deleted is False


@pytest.mark.asyncio
async def test_document_repository_lock_unlock(db):
    doc = MagicMock()
    repo = DocumentRepository(db)
    await repo.lock(doc, user_id=1)
    assert doc.locked_by_id == 1
    await repo.unlock(doc)
    assert doc.locked_by_id is None


@pytest.mark.asyncio
async def test_revision_repository_update_document_revision(db):
    doc = MagicMock()
    db.execute.return_value = _mock_result(scalar=doc)
    repo = RevisionRepository(db)
    await repo.update_document_revision(1, 2)
    assert doc.current_revision_id == 2


@pytest.mark.asyncio
async def test_approval_workflow_repository_create(db):
    repo = ApprovalWorkflowRepository(db)
    with patch("app.modules.documents.repository.ApprovalWorkflow") as wf_cls, \
         patch("app.modules.documents.repository.ApprovalStage"):
        wf = MagicMock()
        wf.id = 7
        wf_cls.return_value = wf
        result = await repo.create({"document_id": 1}, [{"name": "stage1"}])
    assert result == wf
    db.flush.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_action_task_status_repository(db):
    row = MagicMock()
    row.task_key = "k1"
    row.status = "done"
    db.execute.return_value = _mock_result(items=[row])
    repo = ActionTaskStatusRepository(db)
    result = await repo.get_for_user(1)
    assert result == {"k1": "done"}

    db.reset_mock()
    db.execute.return_value = _mock_result(scalar=None)
    await repo.upsert(1, "k1", "in_progress")
    db.add.assert_called_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delegation_repository(db):
    repo = DelegationRepository(db)
    with patch("app.modules.documents.repository.DocumentDelegation") as deleg_cls:
        deleg = MagicMock()
        deleg_cls.return_value = deleg
        result = await repo.create(user_id=1, delegate_id=2, expires_at=datetime.now(timezone.utc))
        assert result == deleg

    db.reset_mock()
    deleg = MagicMock()
    db.execute.return_value = _mock_result(scalar=deleg)
    result = await repo.get(1)
    assert result == deleg

    db.reset_mock()
    db.execute.return_value = _mock_result(items=[])
    result = await repo.list_active_for_users([], datetime.now(timezone.utc))
    assert result == []
