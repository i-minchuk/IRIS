"""Tests for app.modules.auth.repository."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import UserCreate


@pytest.fixture
def db():
    session = MagicMock(spec=AsyncSession)
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    session.add = MagicMock()
    return session


@pytest.fixture
def repo(db):
    return UserRepository(db)


def _result_mock(value):
    mock = MagicMock()
    mock.scalar_one_or_none.return_value = value
    mock.scalars.return_value.all.return_value = value if isinstance(value, list) else []
    return mock


@pytest.mark.asyncio
async def test_get_by_email(repo, db):
    expected = MagicMock(spec=User)
    db.execute.return_value = _result_mock(expected)
    result = await repo.get_by_email("test@example.com")
    assert result is expected
    db.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_by_username(repo, db):
    expected = MagicMock(spec=User)
    db.execute.return_value = _result_mock(expected)
    result = await repo.get_by_username("testuser")
    assert result is expected


@pytest.mark.asyncio
async def test_get_by_id(repo, db):
    expected = MagicMock(spec=User)
    db.execute.return_value = _result_mock(expected)
    result = await repo.get_by_id(1)
    assert result is expected


@pytest.mark.asyncio
async def test_get_all(repo, db):
    expected = [MagicMock(spec=User), MagicMock(spec=User)]
    db.execute.return_value = _result_mock(expected)
    result = await repo.get_all()
    assert result == expected


@pytest.mark.asyncio
async def test_create(repo, db):
    user_in = UserCreate(
        email="new@example.com",
        username="newuser",
        password="secret123",
        full_name="New User",
    )
    with patch("app.modules.auth.repository.get_password_hash", return_value="hashed"):
        result = await repo.create(user_in)
    db.add.assert_called_once_with(result)
    db.commit.assert_awaited_once()
    db.refresh.assert_awaited_once_with(result)
    assert result.email == user_in.email
    assert result.username == user_in.username
    assert result.is_active is True
    assert result.is_superuser is False


@pytest.mark.asyncio
async def test_update(repo, db):
    user = MagicMock(spec=User)
    user.full_name = "Old Name"
    result = await repo.update(user, full_name="New Name")
    assert result.full_name == "New Name"
    db.commit.assert_awaited_once()
    db.refresh.assert_awaited_once_with(user)
