"""Unit tests for parser base classes."""

from io import BytesIO
from uuid import uuid4

from app.parser.base import BaseParser, ParsedDocument


def test_parsed_document_creation():
    doc = ParsedDocument(
        document_id=uuid4(),
        file_name="test.txt",
        file_type="txt",
        content="hello",
        sections=[{"number": "1", "title": "t", "level": 1, "text": "x"}],
        metadata={"key": "value"},
        entities=[{"type": "t", "value": "v"}],
    )
    assert doc.content == "hello"


def test_base_parser_subclass():
    class DummyParser(BaseParser):
        def parse(self, file_stream, file_name):
            return None

        def supports(self, file_type):
            return file_type == "dummy"

    parser = DummyParser()
    assert parser.supports("dummy") is True
    assert parser.parse(BytesIO(b""), "x") is None
