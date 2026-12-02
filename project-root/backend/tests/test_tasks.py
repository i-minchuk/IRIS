"""Tests for app.tasks.* Celery tasks."""

import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.tasks.celery_app import celery_app
from app.tasks.documents import (
    check_document_deadlines,
    generate_pdf,
    process_file,
)
from app.tasks.notifications import (
    notify_project_members,
    send_email,
    send_push,
)
from app.tasks.reports import export_data, generate_report


@pytest.fixture
def no_retry():
    """Patch task.retry to raise immediately so failures propagate."""
    with patch.object(generate_pdf, "retry", side_effect=RuntimeError("retry")) as g_retry, \
         patch.object(process_file, "retry", side_effect=RuntimeError("retry")) as p_retry, \
         patch.object(check_document_deadlines, "retry", side_effect=RuntimeError("retry")), \
         patch.object(send_email, "retry", side_effect=RuntimeError("retry")), \
         patch.object(notify_project_members, "retry", side_effect=RuntimeError("retry")), \
         patch.object(generate_report, "retry", side_effect=RuntimeError("retry")), \
         patch.object(export_data, "retry", side_effect=RuntimeError("retry")):
        yield {"generate_pdf": g_retry, "process_file": p_retry}


def _async_session_mock(session=None):
    mock_cls = MagicMock()
    mock_cls.return_value.__aenter__ = AsyncMock(return_value=session or MagicMock())
    mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
    return mock_cls


def test_celery_app_config():
    assert celery_app.main == "iris_tasks"
    assert "app.tasks.documents" in celery_app.conf.include
    assert "app.tasks.reports" in celery_app.conf.include
    assert "app.tasks.notifications" in celery_app.conf.include


def test_generate_pdf_unknown_template(no_retry):
    result = generate_pdf.run(1, template_name="unknown")
    assert result["status"] == "failed"
    assert "unknown template" in result["reason"]


def test_generate_pdf_value_error(no_retry):
    with patch("app.db.session.AsyncSessionLocal", _async_session_mock()), patch(
        "app.modules.documents.title_sheet.collect_title_sheet_fields",
        side_effect=ValueError("not found"),
    ):
        result = generate_pdf.run(1, template_name="title_sheet")
    assert result["status"] == "failed"
    assert result["reason"] == "not found"


def test_generate_pdf_success(no_retry, tmp_path):
    fields = {"number": "DOC-001", "name": "Test Doc"}
    pdf_bytes = b"%PDF-1.4 fake"
    with patch("app.db.session.AsyncSessionLocal", _async_session_mock()), patch(
        "app.modules.documents.title_sheet.collect_title_sheet_fields",
        new_callable=AsyncMock,
    ) as mock_collect, patch(
        "app.modules.documents.title_sheet.build_title_sheet_bytes",
        return_value=pdf_bytes,
    ) as mock_build, patch(
        "app.core.config.settings"
    ) as mock_settings:
        mock_collect.return_value = fields
        mock_settings.IRIS_STORAGE_ROOT = str(tmp_path)
        result = generate_pdf.run(1, template_name="title_sheet")
    assert result["status"] == "completed"
    assert result["document_id"] == 1
    assert "DOC-001" in result["file_name"]
    mock_build.assert_called_once_with(fields)


def test_process_file_not_found(no_retry):
    result = process_file.run("/nonexistent/file.txt", "extract_text")
    assert result["status"] == "failed"
    assert result["reason"] == "file not found"


def test_process_file_unknown_operation(tmp_path, no_retry):
    path = tmp_path / "file.txt"
    path.write_text("hello")
    result = process_file.run(str(path), "unknown")
    assert result["status"] == "failed"
    assert "unknown operation" in result["reason"]


def test_process_file_extract_text(tmp_path, no_retry):
    path = tmp_path / "file.txt"
    path.write_text("hello world")
    parsed = MagicMock()
    parsed.file_name = "file.txt"
    parsed.file_type = "txt"
    parsed.content = "hello world"
    parsed.sections = []
    parsed.entities = []
    with patch("app.parser.factory.ParserFactory.parse", return_value=parsed):
        result = process_file.run(str(path), "extract_text")
    assert result["status"] == "completed"
    assert result["chars"] == 11


def test_process_file_extract_text_value_error(tmp_path, no_retry):
    path = tmp_path / "file.bin"
    path.write_bytes(b"data")
    with patch(
        "app.parser.factory.ParserFactory.parse",
        side_effect=ValueError("unsupported"),
    ):
        result = process_file.run(str(path), "extract_text")
    assert result["status"] == "failed"
    assert "unsupported" in result["reason"]


def test_process_file_index(tmp_path, no_retry):
    path = tmp_path / "file.txt"
    path.write_text("content")
    parsed = MagicMock()
    parsed.file_name = "file.txt"
    parsed.file_type = "txt"
    parsed.content = "content"
    parsed.sections = []
    parsed.entities = []
    indexer = MagicMock()
    indexer.collection = "test-collection"
    with patch("app.parser.factory.ParserFactory.parse", return_value=parsed), patch(
        "app.parser.indexer.DocumentIndexer", return_value=indexer
    ), patch.object(indexer, "index", new_callable=AsyncMock) as mock_index:
        mock_index.return_value = ["chunk-1", "chunk-2"]
        result = process_file.run(str(path), "index")
    assert result["status"] == "completed"
    assert result["chunks"] == 2


def test_check_document_deadlines(no_retry):
    expected = {"reminded": 1, "escalated": 0, "escalated_level2": 0}
    with patch("app.db.session.AsyncSessionLocal", _async_session_mock()), patch(
        "app.modules.documents.service.DocumentService"
    ) as mock_service_cls:
        mock_service = MagicMock()
        mock_service.check_document_deadlines = AsyncMock(return_value=expected)
        mock_service_cls.return_value = mock_service
        result = check_document_deadlines.run()
    assert result == expected


def test_send_email_skipped(no_retry):
    with patch(
        "app.tasks.notifications.core_send_email", new_callable=AsyncMock
    ) as mock_send:
        mock_send.return_value = None
        result = send_email.run("to@example.com", "subj", "body")
    assert result["status"] == "skipped"
    assert result["reason"] == "email_not_configured"


def test_send_email_completed(no_retry):
    with patch(
        "app.tasks.notifications.core_send_email", new_callable=AsyncMock
    ) as mock_send:
        mock_send.return_value = 202
        result = send_email.run(
            "to@example.com", "subj", "body", html="<p>body</p>"
        )
    assert result["status"] == "completed"
    assert result["http_status"] == 202
    mock_send.assert_awaited_once_with(
        "to@example.com", "subj", "<p>body</p>", "body"
    )


def test_send_push():
    result = send_push.run(1, "title", "msg")
    assert result["status"] == "skipped"
    assert result["reason"] == "no_push_service_configured"


def test_notify_project_members_not_found(no_retry):
    session = MagicMock()
    session.get = AsyncMock(return_value=None)
    with patch("app.tasks.notifications.AsyncSessionLocal", _async_session_mock(session)):
        result = notify_project_members.run(1, "event", {})
    assert result["status"] == "failed"
    assert result["reason"] == "project_not_found"


def test_notify_project_members_no_members(no_retry):
    project = MagicMock()
    project.manager_id = None
    project.created_by_id = None
    session = MagicMock()
    session.get = AsyncMock(return_value=project)
    with patch("app.tasks.notifications.AsyncSessionLocal", _async_session_mock(session)):
        result = notify_project_members.run(1, "event", {})
    assert result["status"] == "skipped"
    assert result["reason"] == "no_members"


def test_notify_project_members_email_not_configured(no_retry):
    project = MagicMock()
    project.manager_id = 1
    project.created_by_id = None
    user = MagicMock()
    user.id = 1
    user.email = "user@example.com"
    user.email_notifications_enabled = True
    user.is_active = True
    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = [user]
    session = MagicMock()
    session.get = AsyncMock(return_value=project)
    session.execute = AsyncMock(return_value=result_mock)
    with patch("app.tasks.notifications.AsyncSessionLocal", _async_session_mock(session)), patch(
        "app.tasks.notifications.email_configured", return_value=False
    ):
        result = notify_project_members.run(1, "event", {})
    assert result["status"] == "skipped"
    assert result["reason"] == "email_not_configured"


def test_generate_report_bad_format(no_retry):
    result = generate_report.run("test", {"format": "docx"})
    assert result["status"] == "failed"
    assert "docx" in result["error"]


def test_generate_report_value_error(no_retry):
    with patch(
        "app.tasks.reports._build_report", side_effect=ValueError("bad type")
    ):
        result = generate_report.run("test", {})
    assert result["status"] == "failed"
    assert result["error"] == "bad type"


def test_generate_report_success(no_retry):
    report = MagicMock()
    report.rows = [MagicMock(), MagicMock()]
    with patch(
        "app.tasks.reports._build_report", new_callable=AsyncMock
    ) as mock_build, patch(
        "app.tasks.reports.report_to_xlsx_bytes", return_value=b"xlsx"
    ) as mock_xlsx, patch(
        "app.tasks.reports._save_file", return_value="report.xlsx"
    ):
        mock_build.return_value = report
        result = generate_report.run("test", {})
    assert result["status"] == "completed"
    assert result["format"] == "xlsx"
    assert result["rows"] == 2
    mock_xlsx.assert_called_once_with(report)


def test_export_data_unknown_model(no_retry):
    result = export_data.run("unknown", "csv")
    assert result["status"] == "failed"
    assert "Неизвестная модель" in result["error"]


def test_export_data_unknown_format(no_retry):
    result = export_data.run("projects", "xml")
    assert result["status"] == "failed"
    assert "Неподдерживаемый формат" in result["error"]


def test_export_data_json(no_retry):
    from app.modules.projects.models import Project

    row = Project(id=1, name="Test Project", code="TP-1")
    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = [row]
    session = MagicMock()
    session.execute = AsyncMock(return_value=result_mock)
    with patch("app.tasks.reports.AsyncSessionLocal", _async_session_mock(session)), patch(
        "app.tasks.reports._save_file", return_value="export.json"
    ):
        result = export_data.run("projects", "json")
    assert result["status"] == "completed"
    assert result["format"] == "json"
    assert result["rows"] == 1
