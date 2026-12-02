"""Direct unit tests for document dependencies router functions."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.modules.documents import dependencies as deps_router
from app.modules.documents.schemas import (
    DocumentDependencyCreate,
    DocumentDependencyUpdate,
)


def _doc(doc_id, project_id):
    d = MagicMock()
    d.id = doc_id
    d.project_id = project_id
    return d


def _dep(dep_id=1, src=1, tgt=2, project_id=1):
    d = MagicMock()
    d.id = dep_id
    d.source_document_id = src
    d.target_document_id = tgt
    d.project_id = project_id
    d.dependency_type = "finish_to_start"
    d.lag_hours = 0
    return d


@pytest.fixture
def db():
    d = AsyncMock()
    d.get = AsyncMock()
    d.execute = AsyncMock()
    d.scalars = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    d.scalar = AsyncMock(return_value=None)
    d.commit = AsyncMock()
    d.refresh = AsyncMock()
    d.delete = AsyncMock()
    d.add = MagicMock()
    return d


@pytest.mark.asyncio
async def test_create_dependency_success(db):
    db.get.side_effect = [_doc(1, 1), _doc(2, 1)]
    data = DocumentDependencyCreate(
        source_document_id=1, target_document_id=2, project_id=1
    )
    result = await deps_router.create_dependency(data, db)
    assert result is not None


@pytest.mark.asyncio
async def test_create_dependency_missing_doc(db):
    db.get.side_effect = [None, _doc(2, 1)]
    data = DocumentDependencyCreate(
        source_document_id=1, target_document_id=2, project_id=1
    )
    with pytest.raises(HTTPException):
        await deps_router.create_dependency(data, db)


@pytest.mark.asyncio
async def test_create_dependency_different_projects(db):
    db.get.side_effect = [_doc(1, 1), _doc(2, 2)]
    data = DocumentDependencyCreate(
        source_document_id=1, target_document_id=2, project_id=1
    )
    with pytest.raises(HTTPException):
        await deps_router.create_dependency(data, db)


@pytest.mark.asyncio
async def test_create_dependency_duplicate(db):
    db.get.side_effect = [_doc(1, 1), _doc(2, 1)]
    db.scalar.return_value = _dep()
    data = DocumentDependencyCreate(
        source_document_id=1, target_document_id=2, project_id=1
    )
    with pytest.raises(HTTPException):
        await deps_router.create_dependency(data, db)


@pytest.mark.asyncio
async def test_list_dependencies(db):
    db.scalars.return_value.all.return_value = [_dep()]
    result = await deps_router.list_dependencies(project_id=1, session=db)
    assert len(result) == 1


@pytest.mark.asyncio
async def test_update_dependency(db):
    dep = _dep()
    db.get.return_value = dep
    data = DocumentDependencyUpdate(dependency_type="start_to_start")
    result = await deps_router.update_dependency(1, data, db)
    assert result is dep
    assert dep.dependency_type == "start_to_start"


@pytest.mark.asyncio
async def test_update_dependency_not_found(db):
    db.get.return_value = None
    with pytest.raises(HTTPException):
        await deps_router.update_dependency(1, DocumentDependencyUpdate(), db)


@pytest.mark.asyncio
async def test_delete_dependency(db):
    dep = _dep()
    db.get.return_value = dep
    result = await deps_router.delete_dependency(1, db)
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_get_dependency_graph(db):
    doc = MagicMock()
    doc.id = 1
    doc.number = "N"
    doc.name = "Doc"
    doc.doc_type = "DWG"
    doc.status = "draft"
    doc.planned_start = None
    doc.planned_end = None
    doc.actual_start = None
    doc.actual_end = None
    doc.duration_hours = None
    dep = _dep()
    db.scalars.return_value.all.side_effect = [[doc], [dep]]
    graph = await deps_router.get_dependency_graph(project_id=1, session=db)
    assert graph.project_id == 1
    assert len(graph.nodes) == 1
    assert len(graph.edges) == 1
