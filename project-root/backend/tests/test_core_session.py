"""Unit tests for app.core.session."""
from datetime import datetime, timedelta, timezone

import pytest

from app.core import session


@pytest.fixture(autouse=True)
def _clear_memory_sessions():
    session._memory_sessions.clear()
    old_redis = session.redis_client
    session.redis_client = "unavailable"
    yield
    session._memory_sessions.clear()
    session.redis_client = old_redis


def test_get_session_redis_unavailable():
    session.redis_client = None
    assert session.get_session_redis() is None


def test_create_and_get_session():
    sid = session.SessionStore.create_session(1, {"email": "a@b.com"})
    assert sid
    data = session.SessionStore.get_session(sid)
    assert data["user_id"] == 1
    assert data["data"]["email"] == "a@b.com"


def test_get_session_missing():
    assert session.SessionStore.get_session("nonexistent") is None


def test_get_session_expired():
    sid = session.SessionStore.create_session(1, {})
    session._memory_sessions[sid]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert session.SessionStore.get_session(sid) is None


def test_delete_session():
    sid = session.SessionStore.create_session(1, {})
    session.SessionStore.delete_session(sid)
    assert session.SessionStore.get_session(sid) is None


def test_refresh_session():
    sid = session.SessionStore.create_session(1, {})
    old_expires = session._memory_sessions[sid]["expires_at"]
    session.SessionStore.refresh_session(sid)
    assert session._memory_sessions[sid]["expires_at"] >= old_expires
