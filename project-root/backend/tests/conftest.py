"""Pytest fixtures and configuration for ДокПоток IRIS backend tests."""
import asyncio

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from unittest.mock import AsyncMock, MagicMock

from app.main import app
from app.models import Base
from app.modules.auth.models import User
from app.db.session import get_db


@pytest.fixture(scope="module")
def event_loop():
    """Module-scoped event loop for async fixtures."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_db():
    """Mock async database session."""
    return AsyncMock(spec=AsyncSession)


@pytest.fixture
def client(mock_db):
    """TestClient with mocked database."""
    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def mock_user():
    """Mock authenticated user with primitive attributes for JSON serialization."""
    user = MagicMock(spec=User)
    user.id = 1
    user.email = "test@example.com"
    user.username = "testuser"
    user.full_name = "Test User"
    user.role = "engineer"
    user.is_active = True
    user.is_superuser = False
    user.totp_enabled = False
    user.totp_secret = None
    user.telegram_chat_id = None
    user.birthdate = None
    user.created_at = None
    return user


@pytest.fixture
def client_with_auth(mock_db, mock_user):
    """TestClient with mocked auth and database."""
    from app.modules.auth.deps import get_current_active_user

    async def override_get_db():
        yield mock_db

    async def override_get_current_user():
        return mock_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_active_user] = override_get_current_user
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
async def async_db():
    """Real in-memory SQLite async session for integration tests."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        future=True,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def client_with_admin_db():
    """TestClient with a real in-memory SQLite database and admin user."""
    from app.modules.auth.deps import get_current_active_user

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        future=True,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        from app.modules.auth.models import User as UserModel
        user_row = UserModel(
            id=1,
            email="admin@example.com",
            username="admin",
            full_name="Admin User",
            role="admin",
            is_active=True,
            is_superuser=True,
            hashed_password="hashed",
        )
        session.add(user_row)
        await session.commit()

        async def override_get_db():
            yield session

        user = MagicMock(spec=User)
        user.id = 1
        user.email = "admin@example.com"
        user.username = "admin"
        user.full_name = "Admin User"
        user.role = "admin"
        user.is_active = True
        user.is_superuser = True
        user.totp_enabled = False
        user.totp_secret = None
        user.telegram_chat_id = None
        user.birthdate = None
        user.created_at = None

        async def override_get_current_user():
            return user

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_active_user] = override_get_current_user
        yield TestClient(app)
    app.dependency_overrides.clear()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="module")
async def client_with_project_db():
    """TestClient with real DB, admin user and a seed project (module-scoped)."""
    from app.modules.auth.deps import get_current_active_user
    from app.modules.projects.models import Project

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        future=True,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        from app.modules.auth.models import User as UserModel
        user_row = UserModel(
            id=1,
            email="admin@example.com",
            username="admin",
            full_name="Admin User",
            role="admin",
            is_active=True,
            is_superuser=True,
            hashed_password="hashed",
        )
        session.add(user_row)
        project = Project(
            id=1,
            name="Test Project",
            code="TP-001",
            status="active",
            created_by_id=1,
        )
        session.add(project)
        await session.commit()

        async def override_get_db():
            yield session

        user = MagicMock(spec=User)
        user.id = 1
        user.email = "admin@example.com"
        user.username = "admin"
        user.full_name = "Admin User"
        user.role = "admin"
        user.is_active = True
        user.is_superuser = True
        user.totp_enabled = False
        user.totp_secret = None
        user.telegram_chat_id = None
        user.birthdate = None
        user.created_at = None

        async def override_get_current_user():
            return user

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_active_user] = override_get_current_user
        yield TestClient(app)
    app.dependency_overrides.clear()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def client_with_db():
    """TestClient with a real in-memory SQLite database."""
    from app.modules.auth.deps import get_current_active_user

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        future=True,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        # Seed an active user for endpoints that query the DB by user attributes
        from app.modules.auth.models import User as UserModel
        user_row = UserModel(
            id=1,
            email="test@example.com",
            username="testuser",
            full_name="Test User",
            role="engineer",
            is_active=True,
            is_superuser=False,
            hashed_password="hashed",
        )
        session.add(user_row)
        await session.commit()

        async def override_get_db():
            yield session

        user = MagicMock(spec=User)
        user.id = 1
        user.email = "test@example.com"
        user.username = "testuser"
        user.full_name = "Test User"
        user.role = "engineer"
        user.is_active = True
        user.is_superuser = False
        user.totp_enabled = False
        user.totp_secret = None
        user.telegram_chat_id = None
        user.birthdate = None
        user.created_at = None

        async def override_get_current_user():
            return user

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_active_user] = override_get_current_user
        yield TestClient(app)
    app.dependency_overrides.clear()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
