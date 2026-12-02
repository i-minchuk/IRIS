"""Direct unit tests for title sheet generation helpers."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.modules.documents.title_sheet import (
    STATUS_LABELS,
    _fit_text,
    _resolve_font_path,
    build_title_sheet_bytes,
    collect_title_sheet_fields,
)


def test_status_labels():
    assert STATUS_LABELS["approved"] == "Утверждён"


def test_resolve_font_path_fallback(monkeypatch):
    monkeypatch.setattr(
        "app.modules.documents.title_sheet.FONT_CANDIDATES",
        [MagicMock(is_file=lambda: False)],
    )
    with pytest.raises(RuntimeError):
        _resolve_font_path()


def test_fit_text_no_shrink():
    font = MagicMock()
    font.text_length = lambda text, size: len(text) * size
    assert _fit_text(font, "abc", size=1, width=100) == "abc"


def test_fit_text_shrink():
    font = MagicMock()
    font.text_length = lambda text, size: len(text) * size * 10
    result = _fit_text(font, "abcdef", size=1, width=20)
    assert result.endswith("…")


@pytest.mark.asyncio
async def test_collect_title_sheet_fields():
    doc = MagicMock()
    doc.id = 1
    doc.number = "N-001"
    doc.name = "Doc"
    doc.doc_type = "DWG"
    doc.status = "approved"
    doc.project_id = 1
    doc.author_id = 2
    doc.created_at = datetime(2025, 1, 1, tzinfo=timezone.utc)
    doc.planned_ready = datetime(2025, 2, 1, tzinfo=timezone.utc)

    project = MagicMock()
    project.name = "Project"
    project.code = "P-1"

    author = MagicMock()
    author.full_name = "Author"
    author.username = None
    author.email = None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=[doc, project, author])
    db.execute.return_value = MagicMock(scalar_one_or_none=MagicMock(return_value="R1"))

    fields = await collect_title_sheet_fields(db, 1)
    assert fields["number"] == "N-001"
    assert fields["project_name"] == "Project"
    assert fields["author"] == "Author"
    assert fields["revision"] == "R1"


@pytest.mark.asyncio
async def test_collect_title_sheet_fields_not_found():
    db = AsyncMock()
    db.get = AsyncMock(return_value=None)
    with pytest.raises(ValueError):
        await collect_title_sheet_fields(db, 99)


def test_build_title_sheet_bytes():
    import fitz

    with patch(
        "app.modules.documents.title_sheet._resolve_font_path",
        return_value=MagicMock(),
    ), patch("app.modules.documents.title_sheet.fitz") as MockFitz:
        page = MagicMock()
        page.rect = fitz.Rect(0, 0, 595, 842)
        page.draw_rect = MagicMock()
        page.draw_line = MagicMock()
        mock_doc = MagicMock()
        mock_doc.new_page.return_value = page
        mock_doc.tobytes.return_value = b"pdf"
        MockFitz.open.return_value = mock_doc
        mock_font = MagicMock()
        mock_font.text_length = lambda text, size: len(text) * size
        MockFitz.Font.return_value = mock_font
        MockFitz.paper_rect.return_value = fitz.Rect(0, 0, 595, 842)
        MockFitz.TextWriter.return_value = MagicMock(write_text=MagicMock())
        MockFitz.Rect = fitz.Rect

        fields = {
            "project_name": "Project",
            "project_code": "P",
            "name": "Name",
            "number": "N",
            "status": "Approved",
            "revision": "1",
            "author": "Author",
            "created": "01.01.2025",
            "planned_ready": "01.02.2025",
        }
        pdf = build_title_sheet_bytes(fields)
        assert pdf == b"pdf"
        mock_doc.tobytes.assert_called_once()
