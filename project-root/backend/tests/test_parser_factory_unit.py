"""Unit tests for ParserFactory."""

from io import BytesIO
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from app.parser.base import ParsedDocument
from app.parser.factory import ParserFactory


def test_get_parser_found():
    mock_parser = MagicMock()
    mock_parser.supports = MagicMock(side_effect=lambda ext: ext == "pdf")
    with patch.object(ParserFactory, "_parsers", [mock_parser]):
        result = ParserFactory.get_parser("doc.PDF")
        assert result == mock_parser


def test_get_parser_not_found():
    with patch.object(ParserFactory, "_parsers", []):
        with pytest.raises(ValueError, match="Нет парсера"):
            ParserFactory.get_parser("doc.unknown")


def test_parse():
    expected = ParsedDocument(
        document_id=uuid4(),
        file_name="a.txt",
        file_type="txt",
        content="hello",
        sections=[],
        metadata={},
        entities=[],
    )
    mock_parser = MagicMock()
    mock_parser.supports = MagicMock(side_effect=lambda ext: ext == "txt")
    mock_parser.parse.return_value = expected
    with patch.object(ParserFactory, "_parsers", [mock_parser]):
        stream = BytesIO(b"hello")
        result = ParserFactory.parse(stream, "a.txt")
        assert result == expected
        mock_parser.parse.assert_called_once_with(stream, "a.txt")
