"""Unit tests for core exception handlers."""

from unittest.mock import MagicMock

import pytest
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import http_exception_handler, validation_exception_handler


@pytest.mark.asyncio
async def test_http_exception_handler():
    request = MagicMock()
    request.method = "GET"
    request.url.path = "/test"
    exc = StarletteHTTPException(status_code=404, detail="not found")
    resp = await http_exception_handler(request, exc)
    assert resp.status_code == 404
    assert resp.body == b'{"detail":"not found","path":"/test","type":"http_error"}'


@pytest.mark.asyncio
async def test_validation_exception_handler():
    request = MagicMock()
    request.method = "POST"
    request.url.path = "/items"
    exc = RequestValidationError(errors=[{"loc": ["body", "name"], "msg": "required", "type": "missing"}])
    resp = await validation_exception_handler(request, exc)
    assert resp.status_code == 422
    body = resp.body.decode()
    assert "Validation error" in body
    assert "/items" in body
