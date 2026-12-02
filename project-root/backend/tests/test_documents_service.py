"""Direct async tests for app.modules.documents.service."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.modules.documents.service import DocumentService, business_hours_between


def _mock_doc(**kwargs):
    doc = MagicMock()
    doc.id = kwargs.get("id", 1)
    doc.number = kwargs.get("number", "DOC-1")
    doc.name = kwargs.get("name", "Doc")
    doc.doc_type = kwargs.get("doc_type", "KM")
    doc.status = kwargs.get("status", "draft")
    doc.project_id = kwargs.get("project_id", 1)
    doc.section_id = kwargs.get("section_id", None)
    doc.author_id = kwargs.get("author_id", 1)
    doc.assignee_ids = kwargs.get("assignee_ids", [])
    doc.content = kwargs.get("content", {})
    doc.revisions = kwargs.get("revisions", [])
    doc.locked_by = kwargs.get("locked_by", None)
    doc.locked_by_id = kwargs.get("locked_by_id", None)
    doc.planned_end = kwargs.get("planned_end", None)
    doc.planned_ready = kwargs.get("planned_ready", None)
    doc.created_at = kwargs.get("created_at", datetime.now(timezone.utc))
    doc.is_deleted = kwargs.get("is_deleted", False)
    doc.deleted_at = kwargs.get("deleted_at", None)
    doc.delete_reason = kwargs.get("delete_reason", None)
    doc.ai_classified_type = None
    doc.ai_confidence = None
    doc.discipline = kwargs.get("discipline", None)
    doc.variables_snapshot = kwargs.get("variables_snapshot", {})
    doc.standard_ids = kwargs.get("standard_ids", [])
    doc.process_task_id = kwargs.get("process_task_id", None)
    doc.crs_code = kwargs.get("crs_code", None)
    doc.crs_approved_date = kwargs.get("crs_approved_date", None)
    return doc


def _mock_service():
    db = AsyncMock()
    service = DocumentService(db)
    service.doc_repo = AsyncMock()
    service.revision_repo = AsyncMock()
    service.workflow_repo = AsyncMock()
    service.action_task_repo = AsyncMock()
    service.notif_repo = AsyncMock()
    service.delegation_repo = AsyncMock()
    return service, db


def test_business_hours_between():
    # 06:00 UTC == 09:00 MSK; 16:00 UTC == 19:00 MSK -> full business day = 10 h
    start = datetime(2026, 1, 5, 6, tzinfo=timezone.utc)  # monday
    end = datetime(2026, 1, 5, 16, tzinfo=timezone.utc)
    assert business_hours_between(start, end) == 10.0


def test_business_hours_between_negative():
    start = datetime(2026, 1, 5, 18, tzinfo=timezone.utc)
    end = datetime(2026, 1, 5, 8, tzinfo=timezone.utc)
    assert business_hours_between(start, end) == 0.0


@pytest.mark.asyncio
async def test_list_documents():
    service, db = _mock_service()
    doc = _mock_doc(id=1, number="DOC-1")
    service.doc_repo.get_by_project = AsyncMock(return_value=[doc])
    db.scalar = AsyncMock(return_value=1)
    result = await service.list_documents(project_id=1)
    assert len(result) == 1
    assert result[0]["number"] == "DOC-1"


@pytest.mark.asyncio
async def test_get_document():
    service, db = _mock_service()
    doc = _mock_doc(id=1, locked_by=MagicMock(id=2, full_name="Other"))
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    result = await service.get_document(1)
    assert result["id"] == 1
    assert result["locked_by_user"]["id"] == 2


@pytest.mark.asyncio
async def test_get_document_not_found():
    service, db = _mock_service()
    service.doc_repo.get_by_id = AsyncMock(return_value=None)
    with pytest.raises(Exception) as exc_info:
        await service.get_document(999)
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_create_document():
    service, db = _mock_service()
    doc = _mock_doc(id=42, name="New")
    service.doc_repo.create = AsyncMock(return_value=doc)
    with patch("app.modules.documents.service.classify_document", new_callable=AsyncMock, return_value={"type": "KM", "confidence": 0.9}), \
         patch.object(service, "_notify_assignees", new_callable=AsyncMock):
        result = await service.create_document({"name": "New", "assignee_ids": [2]}, user_id=1)
    assert result["id"] == 42


@pytest.mark.asyncio
async def test_copy_document():
    service, db = _mock_service()
    doc = _mock_doc(id=1, name="Original")
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    service.doc_repo.create = AsyncMock(return_value=_mock_doc(id=2, name="Original (копия)"))
    result = await service.copy_document(1, user_id=1)
    assert "копия" in result["name"]


@pytest.mark.asyncio
async def test_copy_document_not_found():
    service, db = _mock_service()
    service.doc_repo.get_by_id = AsyncMock(return_value=None)
    with pytest.raises(Exception) as exc_info:
        await service.copy_document(999, 1)
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_soft_delete_document():
    service, db = _mock_service()
    doc = _mock_doc(id=1)
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    service.doc_repo.soft_delete = AsyncMock(return_value=_mock_doc(id=1, is_deleted=True))
    result = await service.soft_delete_document(1, user_id=1, reason="test")
    assert result["is_deleted"] is True


@pytest.mark.asyncio
async def test_restore_document():
    service, db = _mock_service()
    doc = _mock_doc(id=1, is_deleted=True)
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    service.doc_repo.restore = AsyncMock(return_value=_mock_doc(id=1, is_deleted=False))
    result = await service.restore_document(1)
    assert result["is_deleted"] is False


@pytest.mark.asyncio
async def test_lock_document():
    service, db = _mock_service()
    doc = _mock_doc(id=1, locked_by_id=None)
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    service.doc_repo.lock = AsyncMock(return_value=_mock_doc(id=1, locked_by_id=1))
    result = await service.lock_document(1, user_id=1)
    assert result["locked_by_id"] == 1


@pytest.mark.asyncio
async def test_lock_document_already_locked():
    service, db = _mock_service()
    doc = _mock_doc(id=1, locked_by_id=99)
    locker = MagicMock()
    locker.full_name = "Other"
    locker.email = "other@example.com"
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = locker
    db.execute = AsyncMock(return_value=result_mock)
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    with pytest.raises(Exception) as exc_info:
        await service.lock_document(1, user_id=1)
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_unlock_document():
    service, db = _mock_service()
    doc = _mock_doc(id=1, locked_by_id=1)
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    service.doc_repo.unlock = AsyncMock(return_value=_mock_doc(id=1, locked_by_id=None))
    result = await service.unlock_document(1, user_id=1)
    assert result["locked_by_id"] is None


@pytest.mark.asyncio
async def test_create_revision():
    service, db = _mock_service()
    rev = MagicMock()
    rev.id = 7
    rev.number = "A"
    rev.status = "draft"
    service.revision_repo.create = AsyncMock(return_value=rev)
    service.revision_repo.update_document_revision = AsyncMock()
    result = await service.create_revision(1, {"number": "A"}, user_id=1)
    assert result["id"] == 7


@pytest.mark.asyncio
async def test_bulk_import_documents():
    service, db = _mock_service()
    service.doc_repo.create = AsyncMock(return_value=_mock_doc(id=3, number="IMP-1", name="Imported"))
    result = await service.bulk_import_documents([{"number": "IMP-1", "name": "Imported"}], user_id=1)
    assert len(result) == 1


@pytest.mark.asyncio
async def test_submit_for_approval():
    service, db = _mock_service()
    doc = _mock_doc(id=1, status="draft")
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    wf = MagicMock()
    wf.id = 10
    wf.status = "in_progress"
    service.workflow_repo.create = AsyncMock(return_value=wf)
    service.doc_repo.update = AsyncMock(return_value=_mock_doc(id=1, status="crs_pending"))
    result = await service.submit_for_approval(1, user_id=1)
    assert result["status"] == "crs_pending"


@pytest.mark.asyncio
async def test_submit_for_approval_conflict():
    service, db = _mock_service()
    doc = _mock_doc(id=1, status="crs_pending")
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    with pytest.raises(Exception) as exc_info:
        await service.submit_for_approval(1, user_id=1)
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_submit_for_review():
    service, db = _mock_service()
    doc = _mock_doc(id=1, status="draft", assignee_ids=[2])
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    service.doc_repo.update = AsyncMock(return_value=_mock_doc(id=1, status="in_review", assignee_ids=[2]))
    with patch.object(service, "_notify_pending_approvers", new_callable=AsyncMock):
        result = await service.submit_for_review(1, user_id=1)
    assert result["status"] == "in_review"


@pytest.mark.asyncio
async def test_submit_for_review_conflict():
    service, db = _mock_service()
    doc = _mock_doc(id=1, status="approved")
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    with pytest.raises(Exception) as exc_info:
        await service.submit_for_review(1, user_id=1)
    assert exc_info.value.status_code == 409


def _mock_user_result(user_id: int, full_name: str = "User"):
    user = MagicMock()
    user.id = user_id
    user.full_name = full_name
    user.email = f"user{user_id}@example.com"
    result = MagicMock()
    result.scalar_one_or_none.return_value = user
    result.scalars.return_value.all.return_value = [user]
    return result


@pytest.mark.asyncio
async def test_approve_document_single_approver():
    service, db = _mock_service()
    doc = _mock_doc(id=1, status="in_review", assignee_ids=[], author_id=5)
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    service.doc_repo.update = AsyncMock(return_value=_mock_doc(id=1, status="approved"))
    db.execute = AsyncMock(return_value=_mock_user_result(1))
    with patch("app.modules.documents.service.GamificationService") as mock_gamification:
        mock_gamification.return_value.award_event = AsyncMock()
        result = await service.approve_document(1, user_id=1)
    assert result["status"] == "approved"
    assert result["approved"] is True


@pytest.mark.asyncio
async def test_approve_document_chain():
    service, db = _mock_service()
    doc = _mock_doc(id=1, status="in_review", assignee_ids=[1, 2], author_id=5)
    doc.content = {}
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    service.doc_repo.update = AsyncMock(return_value=_mock_doc(id=1, status="in_review", assignee_ids=[1, 2]))
    db.execute = AsyncMock(side_effect=[_mock_user_result(1), _mock_user_result(2)])
    db.get = AsyncMock(return_value=None)
    with patch("app.modules.documents.service.GamificationService") as mock_gamification:
        mock_gamification.return_value.award_event = AsyncMock()
        with patch.object(service, "_notify_pending_approvers", new_callable=AsyncMock):
            result = await service.approve_document(1, user_id=1)
    assert result["status"] == "in_review"
    assert result["pending_approvers"]


@pytest.mark.asyncio
async def test_approval_feed():
    service, db = _mock_service()
    doc = _mock_doc(id=1, content={"approvals": [{"user_id": 1, "approved_at": "2026-01-01T00:00:00"}]})
    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = [doc]
    db.execute = AsyncMock(return_value=result_mock)
    result = await service.approval_feed(limit=10)
    assert len(result) == 1


@pytest.mark.asyncio
async def test_action_task_statuses():
    service, db = _mock_service()
    service.action_task_repo.get_for_user = AsyncMock(return_value={"k1": "done"})
    result = await service.get_action_task_statuses(1)
    assert result == {"k1": "done"}


@pytest.mark.asyncio
async def test_set_action_task_status_invalid():
    service, db = _mock_service()
    with pytest.raises(Exception) as exc_info:
        await service.set_action_task_status(1, "k1", "invalid")
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_remind_approvers():
    service, db = _mock_service()
    doc = _mock_doc(id=1, status="in_review", assignee_ids=[2])
    doc.content = {}
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    with patch.object(service, "_notify_pending_approvers", new_callable=AsyncMock):
        result = await service.remind_approvers(1, actor_id=1)
    assert result["document_id"] == 1


@pytest.mark.asyncio
async def test_create_delegation():
    service, db = _mock_service()
    delegate = MagicMock()
    delegate.id = 2
    delegate.is_active = True
    delegate.email = "d@example.com"
    db.get = AsyncMock(return_value=delegate)
    row = MagicMock()
    row.id = 1
    row.user_id = 1
    row.delegate_id = 2
    row.expires_at = datetime.now(timezone.utc)
    service.delegation_repo.create = AsyncMock(return_value=row)
    service.notif_repo.create_and_notify = AsyncMock()
    result = await service.create_delegation(user_id=1, delegate_id=2, days=5, actor_id=1)
    assert result["delegate_id"] == 2


@pytest.mark.asyncio
async def test_list_my_delegations():
    service, db = _mock_service()
    row = MagicMock()
    row.id = 1
    row.user_id = 1
    row.delegate_id = 2
    row.expires_at = datetime.now(timezone.utc)
    service.delegation_repo.list_for_user = AsyncMock(return_value=[row])
    other = MagicMock()
    other.full_name = "Other"
    db.get = AsyncMock(return_value=other)
    result = await service.list_my_delegations(1)
    assert len(result["mine"]) == 1


@pytest.mark.asyncio
async def test_cancel_delegation():
    service, db = _mock_service()
    row = MagicMock()
    row.user_id = 1
    row.delegate_id = 2
    service.delegation_repo.get = AsyncMock(return_value=row)
    service.delegation_repo.delete = AsyncMock()
    result = await service.cancel_delegation(1, actor_id=1)
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_render_document():
    service, db = _mock_service()
    doc = _mock_doc(id=1)
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    with patch("app.modules.documents.service.render_document", new_callable=AsyncMock, return_value="rendered"):
        result = await service.render_document(1)
    assert result["rendered"] == "rendered"


@pytest.mark.asyncio
async def test_cascade_update():
    service, db = _mock_service()
    with patch("app.modules.documents.service.cascade_update", new_callable=AsyncMock, return_value={1: {}}) as mock_cascade:
        result = await service.cascade_update(1, ["key"])
    assert result["affected_documents"] == 1


@pytest.mark.asyncio
async def test_index_document_no_content():
    service, db = _mock_service()
    doc = _mock_doc(id=1, content={})
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    result = await service.index_document(1)
    assert result["indexed"] is False


@pytest.mark.asyncio
async def test_index_document_with_file():
    service, db = _mock_service()
    doc = _mock_doc(id=1, content={})
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    parsed = MagicMock()
    parsed.document_id = "uuid"
    with patch("app.parser.factory.ParserFactory.parse", return_value=parsed), \
         patch("app.modules.documents.service.DocumentIndexer") as mock_indexer:
        mock_indexer.return_value.index = AsyncMock(return_value=["chunk1"])
        mock_indexer.return_value.collection = "test"
        result = await service.index_document(1, file_stream=b"data", file_name="doc.pdf")
    assert result["indexed"] is True
    assert result["chunks"] == 1


@pytest.mark.asyncio
async def test_upload_document_file():
    service, db = _mock_service()
    doc = _mock_doc(id=1)
    service.doc_repo.get_by_id = AsyncMock(return_value=doc)
    from unittest.mock import mock_open
    with patch("os.makedirs"), \
         patch("builtins.open", mock_open()), \
         patch.object(service, "create_revision", new_callable=AsyncMock, return_value={"id": 5}), \
         patch.object(service, "index_document", new_callable=AsyncMock, return_value={"indexed": True}):
        result = await service.upload_document_file(1, b"data", "file.pdf", user_id=1)
    assert result["document_id"] == 1
    assert result["revision_id"] == 5


@pytest.mark.asyncio
async def test_start_approval_workflow():
    service, db = _mock_service()
    wf = MagicMock()
    wf.id = 10
    wf.status = "in_progress"
    service.workflow_repo.create = AsyncMock(return_value=wf)
    result = await service.start_approval_workflow(1, {"stages": [{"role": "author"}]})
    assert result["id"] == 10
    assert result["stages_count"] == 1


@pytest.mark.asyncio
async def test_check_document_deadlines_reminder():
    service, db = _mock_service()
    doc = _mock_doc(id=1, status="in_review", assignee_ids=[2], author_id=3)
    doc.planned_end = datetime.now(timezone.utc) + timedelta(hours=2)
    doc.content = {}
    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = [doc]
    db.execute = AsyncMock(return_value=result_mock)
    db.get = AsyncMock(side_effect=lambda model, uid: MagicMock(full_name=f"User{uid}", email=f"u{uid}@example.com"))
    with patch.object(service, "_notify_pending_approvers", new_callable=AsyncMock), \
         patch.object(service.notif_repo, "create_and_notify", new_callable=AsyncMock):
        result = await service.check_document_deadlines()
    assert result["checked"] == 1
    assert result["reminded"] == 1


@pytest.mark.asyncio
async def test_create_delegation_self():
    service, db = _mock_service()
    with pytest.raises(Exception) as exc_info:
        await service.create_delegation(1, 1, 5, actor_id=1)
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_create_delegation_invalid_days():
    service, db = _mock_service()
    with pytest.raises(Exception) as exc_info:
        await service.create_delegation(1, 2, 31, actor_id=1)
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_cancel_delegation_forbidden():
    service, db = _mock_service()
    row = MagicMock()
    row.user_id = 1
    row.delegate_id = 2
    service.delegation_repo.get = AsyncMock(return_value=row)
    actor = MagicMock()
    actor.role = "engineer"
    actor.is_superuser = False
    db.get = AsyncMock(return_value=actor)
    with pytest.raises(Exception) as exc_info:
        await service.cancel_delegation(1, actor_id=99)
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_set_action_task_status_valid():
    service, db = _mock_service()
    service.action_task_repo.upsert = AsyncMock()
    result = await service.set_action_task_status(1, "k1", "done")
    assert result["status"] == "done"
