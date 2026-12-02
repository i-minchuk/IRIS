"""Unit tests for app.core.permissions."""
from unittest.mock import MagicMock

import pytest

from app.core.permissions import (
    FINANCE_FIELD_NAMES,
    can_write_receipt,
    get_permissions,
    has_permission,
    needs_document_scope,
    redact_finance,
    strip_finance_fields,
)


def _user(role: str, is_superuser: bool = False):
    u = MagicMock()
    u.role = role
    u.is_superuser = is_superuser
    return u


def test_admin_permissions():
    assert "*" in get_permissions(_user("admin"))
    assert has_permission(_user("admin"), "anything") is True


def test_superuser_permissions():
    assert has_permission(_user("engineer", is_superuser=True), "documents.write") is True


def test_engineer_permissions():
    assert has_permission(_user("engineer"), "documents.write") is True
    assert has_permission(_user("engineer"), "finance.read") is False


def test_legacy_role_mapping():
    assert has_permission(_user("manager"), "srm.write") is True


def test_unknown_role_gets_minimal():
    assert has_permission(_user("unknown"), "dashboard.read") is True
    assert has_permission(_user("unknown"), "documents.write") is False


def test_strip_finance_fields():
    payload = {"nmc": 100, "name": "x", "items": [{"amount": 50, "title": "y"}]}
    result = strip_finance_fields(payload)
    assert result["nmc"] is None
    assert result["name"] == "x"
    assert result["items"][0]["amount"] is None
    assert result["items"][0]["title"] == "y"


def test_redact_finance_allowed():
    user = _user("director")
    payload = {"nmc": 100}
    model = MagicMock()
    model.model_validate.return_value = model
    model.model_dump.return_value = payload
    model.return_value = payload
    assert redact_finance(payload, model, user) == payload


def test_redact_finance_denied():
    user = _user("engineer")
    payload = {"nmc": 100}
    model = MagicMock()
    validated = MagicMock()
    validated.model_dump.return_value = {"nmc": 100}
    model.model_validate.return_value = validated
    model.return_value = {"nmc": None}
    result = redact_finance(payload, model, user)
    assert result == {"nmc": None}


def test_needs_document_scope():
    assert needs_document_scope(_user("installer")) is True
    assert needs_document_scope(_user("admin")) is False
    assert needs_document_scope(_user("engineer")) is False


def test_can_write_receipt_with_order_write():
    assert can_write_receipt(_user("mto"), {"status", "note"}) is True


def test_can_write_receipt_only_status():
    assert can_write_receipt(_user("storekeeper"), {"status"}) is True


def test_can_write_receipt_blocked():
    assert can_write_receipt(_user("storekeeper"), {"status", "quantity"}) is False
