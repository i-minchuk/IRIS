"""Direct unit tests for the document variable engine."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.documents.models import Document
from app.modules.documents.variable_engine import (
    cascade_update,
    collect_variables,
    evaluate_expression,
    find_affected_documents,
    render_document,
    substitute_template,
)
from app.modules.variables.models import Variable


def test_evaluate_expression():
    assert evaluate_expression("1 + 2", {"a": "5"}) == "3"
    assert evaluate_expression("a * 2", {"a": "4"}) == "8.0"
    assert evaluate_expression("bad / 0", {}) is None
    assert evaluate_expression("", {}) is None


def test_substitute_template():
    assert substitute_template("Hello {{name}}!", {"name": "World"}) == "Hello World!"
    assert substitute_template("{{x}} {{y}}", {"x": "1"}) == "1 {{y}}"


def _var(key, value, scope="global", project_id=None, document_id=None, computed=False, expression=None):
    v = MagicMock(spec=Variable)
    v.key = key
    v.value = value
    v.default_value = None
    v.scope = scope
    v.project_id = project_id
    v.document_id = document_id
    v.is_computed = computed
    v.computed_expression = expression
    return v


@pytest.mark.asyncio
async def test_collect_variables():
    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: [_var("a", "1")]))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: [_var("b", "2", scope="project", project_id=1)]))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: [_var("c", "3", scope="document", document_id=1)]))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: [_var("d", None, scope="project", project_id=1, computed=True, expression="a + b")]))),
        ]
    )
    result = await collect_variables(db, project_id=1, document_id=1)
    assert result["a"] == "1"
    assert result["b"] == "2"
    assert result["c"] == "3"
    assert result["d"] == "3.0"


@pytest.mark.asyncio
async def test_render_document():
    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: [_var("name", "World")]))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: []))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: []))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: []))),
        ]
    )
    doc = Document(project_id=1, number="N", name="Doc")
    doc.id = 1
    doc.content = {"template": "Hello {{name}}!"}
    rendered = await render_document(db, doc)
    assert rendered == "Hello World!"


@pytest.mark.asyncio
async def test_find_affected_documents():
    db = AsyncMock()
    doc = Document(project_id=1, number="N", name="Doc")
    doc.id = 1
    doc.content = {"body": "Value: {{price}}"}
    db.execute.return_value = MagicMock(
        scalars=MagicMock(return_value=MagicMock(all=lambda: [doc]))
    )
    affected = await find_affected_documents(db, 1, ["price"])
    assert affected == [doc]


@pytest.mark.asyncio
async def test_cascade_update():
    db = AsyncMock()
    doc = Document(project_id=1, number="N", name="Doc")
    doc.id = 1
    doc.content = {"body": "{{x}}"}
    doc.variables_snapshot = None
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: [doc])))  # find docs
        ] + [
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: [_var("x", "42")]))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: []))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: []))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=lambda: []))),
        ]
    )
    result = await cascade_update(db, 1, ["x"])
    assert 1 in result
    assert result[1] == "42"
