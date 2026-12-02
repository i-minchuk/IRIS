"""Tests for app.modules.documents.crud."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select

from app.modules.documents.crud import (
    create_document,
    delete_document,
    get_document,
    get_documents,
    update_document,
    user_document_access_clause,
    user_has_document_access,
)
from app.modules.documents.models import Document


def _mock_result(items=None, scalar=None):
    result = MagicMock()
    result.scalars.return_value.all.return_value = items or []
    result.scalar_one_or_none.return_value = scalar
    return result


def test_user_document_access_clause():
    clause = user_document_access_clause(5)
    assert "assignee_ids" in str(clause)


def test_user_has_document_access():
    doc = MagicMock()
    doc.assignee_ids = [1, 2]
    doc.author_id = 10
    doc.checker_id = 11
    doc.approver_id = 12
    assert user_has_document_access(doc, 2) is True
    assert user_has_document_access(doc, 99) is False


@pytest.mark.asyncio
async def test_get_documents():
    db = AsyncMock()
    doc = MagicMock()
    doc.id = 1
    db.execute.return_value = _mock_result(items=[doc])
    result = await get_documents(db, project_id=1, status="draft")
    assert result == [doc]
    db.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_document():
    db = AsyncMock()
    doc = MagicMock()
    db.execute.return_value = _mock_result(scalar=doc)
    result = await get_document(db, 1)
    assert result == doc


@pytest.mark.asyncio
async def test_create_document():
    db = AsyncMock()
    doc = MagicMock()
    db.refresh.side_effect = lambda obj, **kw: setattr(obj, "id", 1) or None
    with patch("app.modules.documents.crud.Document", return_value=doc) as mock_cls:
        result = await create_document(db, number="DOC-1", name="Test")
    mock_cls.assert_called_once_with(number="DOC-1", name="Test")
    db.add.assert_called_once_with(doc)
    db.commit.assert_awaited_once()
    assert result == doc


@pytest.mark.asyncio
async def test_update_document():
    db = AsyncMock()
    doc = MagicMock()
    doc.name = "Old"
    db.execute.return_value = _mock_result(scalar=doc)
    result = await update_document(db, 1, name="New")
    assert result == doc
    assert doc.name == "New"


@pytest.mark.asyncio
async def test_update_document_not_found():
    db = AsyncMock()
    db.execute.return_value = _mock_result(scalar=None)
    result = await update_document(db, 999, name="New")
    assert result is None


@pytest.mark.asyncio
async def test_delete_document():
    db = AsyncMock()
    doc = MagicMock()
    db.execute.return_value = _mock_result(scalar=doc)
    result = await delete_document(db, 1)
    assert result is True
    db.delete.assert_awaited_once_with(doc)
    db.commit.assert_awaited_once()
