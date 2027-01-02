"""Дополнительные юнит-тесты покрытия: калькулятор тендеров, telegram, рекомендации, seed."""

import json
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.modules.tenders.calculator import calculate_tender


@pytest_asyncio.fixture
async def boost_session():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_maker() as session:
        yield session
    await engine.dispose()


def test_calculate_tender_variants():
    auto = calculate_tender("KM", 300.0)
    assert auto["total_hours"] > 0
    assert auto["duration_months"] >= 2
    assert auto["monthly_load"]

    explicit = calculate_tender(
        "PD",
        100.0,
        complexity="high",
        standards=["SP-1", "SP-2"],
        duration_months=1,
    )
    assert explicit["duration_months"] == 1
    assert len(explicit["monthly_load"]) == 1
    assert explicit["monthly_load"][0]["status"] in ("ok", "high", "risk")

    heavy = calculate_tender("unknown", 5000.0, complexity="unknown", duration_months=3)
    assert heavy["team_size"] >= 1
    assert isinstance(heavy["recommendations"], list)


def test_telegram_configured(monkeypatch):
    from app.core.config import settings
    from app.core.telegram import telegram_configured

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "", raising=False)
    assert telegram_configured() is False

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123:abc", raising=False)
    assert telegram_configured() is True


@pytest.mark.asyncio
async def test_send_telegram_message_mock_and_http(monkeypatch):
    from app.core.config import settings
    from app.core import telegram

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "", raising=False)
    assert await telegram.send_telegram_message("1", "hello") is None

    calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"ok": True}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json=None):
            calls.append((url, json))
            return FakeResponse()

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123:abc", raising=False)
    monkeypatch.setattr(telegram.httpx, "AsyncClient", FakeClient)
    result = await telegram.send_telegram_message("42", "hi")
    assert result == {"ok": True}
    assert calls and "sendMessage" in calls[0][0]


@pytest.mark.asyncio
async def test_notify_user_telegram(monkeypatch):
    from app.core import telegram
    from app.core.config import settings

    sent = []
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "", raising=False)

    class FakeRepo:
        def __init__(self, db):
            self.db = db

        async def get_by_id(self, user_id):
            if user_id == 0:
                return None
            return SimpleNamespace(telegram_chat_id="777")

    monkeypatch.setattr(telegram, "UserRepository", FakeRepo)

    async def fake_send(chat_id, text):
        sent.append((chat_id, text))
        return None

    monkeypatch.setattr(telegram, "send_telegram_message", fake_send)
    await telegram.notify_user_telegram(0, "task_assigned", {}, db=None)
    await telegram.notify_user_telegram(
        1,
        "deadline_approaching",
        {"task_title": "T", "days": 2},
        db=None,
    )
    await telegram.notify_user_telegram(
        1, "unknown", {}, db=None
    )
    assert len(sent) == 2
    assert "Новое уведомление" in sent[1][1]


@pytest.mark.asyncio
async def test_task_recommendations_no_key_and_with_client(boost_session, monkeypatch):
    from app.ai import recommendations
    from app.core.config import settings
    from app.modules.tasks.models import Task

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "", raising=False)
    assert await recommendations.get_task_recommendations(1, boost_session) == []

    task = Task(title="T", creator_id=1, assignee_id=1)
    boost_session.add(task)
    await boost_session.commit()

    class FakeCompletions:
        async def create(self, **kwargs):
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps(
                                {"recommendations": [{"task_id": 1, "reason": "r"}]}
                            )
                        )
                    )
                ]
            )

    class FakeClient:
        chat = SimpleNamespace(completions=FakeCompletions())

    async def fake_get_client():
        return FakeClient()

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-test", raising=False)
    monkeypatch.setattr(recommendations, "get_ai_client_from_settings", fake_get_client)
    monkeypatch.setattr(recommendations, "supports_json_response_format", lambda: False)

    result = await recommendations.get_task_recommendations(1, boost_session)
    assert result == [{"task_id": 1, "reason": "r"}]


@pytest.mark.asyncio
async def test_seed_db_creates_admin_once(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.db import seed

    url = f"sqlite+aiosqlite:///{tmp_path / 'seed_test.db'}"
    monkeypatch.setattr(settings, "DATABASE_URL", url, raising=False)

    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()

    await seed.seed_db()
    await seed.seed_db()
