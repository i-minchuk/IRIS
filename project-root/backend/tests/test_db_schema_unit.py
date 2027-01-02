"""Тесты автосоздания схемы БД (app/db/schema.py)."""

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine


@pytest.mark.asyncio
async def test_ensure_schema_creates_tables_on_empty_sqlite(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.db.schema import ensure_schema

    url = f"sqlite+aiosqlite:///{tmp_path / 'schema_test.db'}"
    monkeypatch.setattr(settings, "DATABASE_URL", url, raising=False)

    await ensure_schema()

    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            tables = await conn.run_sync(lambda c: inspect(c).get_table_names())
    finally:
        await engine.dispose()

    assert "users" in tables
    assert "projects" in tables

    # Повторный вызов на уже инициализированной БД безопасен
    await ensure_schema()
