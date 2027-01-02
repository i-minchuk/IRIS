"""Прямые вызовы эндпоинтов архива (без TestClient) — покрытие /years и /year/{year}."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.v1.endpoints.archive import (
    export_archive,
    get_timeline,
    get_year_archive,
    list_archive_years,
)
from app.db.base import Base
from app.models.archive import ArchiveEntry
from app.modules.auth.models import User
from app.modules.documents.models import Document
from app.modules.projects.models import Project
from app.modules.remarks.models import Remark
from app.modules.srm.models import Contract, PurchaseOrder, PurchaseRequest
from app.modules.tasks.models import Task
from app.modules.tenders.models import Tender
from app.modules.time_tracking.models import TimeSession


@pytest_asyncio.fixture
async def archive_session():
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


async def _seed(session: AsyncSession, year: int) -> User:
    now = datetime(year, 6, 1, 12, 0, tzinfo=timezone.utc)
    user = User(
        id=1,
        email="admin@example.com",
        username="admin",
        full_name="Admin User",
        role="admin",
        is_active=True,
        is_superuser=True,
        hashed_password="hashed",
    )
    project = Project(
        id=1,
        name="Project A",
        code="PRJ-0001",
        status="active",
        customer_name="Customer",
        created_by_id=1,
        created_at=now,
    )
    session.add_all([user, project])
    await session.flush()

    session.add_all(
        [
            Tender(
                id=1,
                kp_number="KP-1",
                name="Tender A",
                customer_name="Customer",
                project_type="design",
                created_by_id=1,
                project_id=1,
                stage="won",
                status="won",
                nmc=1000.0,
                our_price=900.0,
                created_at=now,
            ),
            Contract(
                id=1,
                number="C-001",
                title="Contract A",
                supplier_id=1,
                supplier_name="Supplier",
                status="active",
                amount=500.0,
                project_id=1,
                project_name="Project A",
                start_date=now,
                created_at=now,
            ),
            Document(
                id=1,
                project_id=1,
                number="DOC-1",
                name="Document A",
                doc_type="specification",
                status="draft",
                author_id=1,
                created_at=now,
            ),
            Remark(
                project_id=1,
                title="Remark A",
                description="desc",
                author_id=1,
                created_at=now,
            ),
            PurchaseRequest(
                id=1,
                number="PR-1",
                title="Request A",
                description="desc",
                project_id=1,
                project_name="Project A",
                requester="admin",
                amount=100.0,
                status="submitted",
                created_at=now,
            ),
            PurchaseOrder(
                id=1,
                number="PO-1",
                contract_id=1,
                supplier_name="Supplier",
                status="draft",
                amount=50.0,
                project_id=1,
                project_name="Project A",
                order_date=now,
                created_at=now,
            ),
            Task(
                id=1,
                title="Task A",
                creator_id=1,
                project_id=1,
                created_at=now,
            ),
            TimeSession(
                id=1,
                user_id=1,
                project_id=1,
                total_duration=7200,
                started_at=now,
            ),
            ArchiveEntry(
                project_id=1,
                entry_type="document",
                source_table="documents",
                source_id=uuid4(),
                title="Archive entry A",
                description="desc",
                tags=["tag1"],
                occurred_at=now,
            ),
        ]
    )
    await session.commit()
    return user


@pytest.mark.asyncio
async def test_list_archive_years_direct(archive_session):
    year = 2024
    user = await _seed(archive_session, year)

    years = await list_archive_years(db=archive_session, current_user=user)
    assert any(y["year"] == year for y in years)
    entry = next(y for y in years if y["year"] == year)
    assert entry["projects_count"] == 1
    assert entry["tenders_count"] == 1


@pytest.mark.asyncio
async def test_get_year_archive_direct(archive_session):
    year = 2024
    user = await _seed(archive_session, year)

    data = await get_year_archive(year, db=archive_session, current_user=user)
    assert data["year"] == year
    assert data["summary"]["projects_count"] == 1
    assert data["summary"]["tenders_count"] == 1
    assert data["summary"]["contracts_count"] == 1
    assert data["summary"]["documents_count"] == 1
    assert data["summary"]["remarks_count"] == 1
    project = data["projects"][0]
    assert project["id"] == 1
    assert len(project["tenders"]) == 1
    assert len(project["contracts"]) == 1
    assert len(project["documents"]) == 1
    assert len(project["remarks"]) == 1
    assert len(project["purchase_requests"]) == 1
    assert len(project["orders"]) == 1
    assert project["tasks_total"] == 1
    assert project["workload"][0]["hours"] == 2.0
    assert len(project["timeline"]) >= 6

    empty = await get_year_archive(1999, db=archive_session, current_user=user)
    assert empty["projects"] == []
    assert empty["summary"]["projects_count"] == 0


@pytest.mark.asyncio
async def test_archive_timeline_and_export_direct(archive_session):
    year = 2024
    user = await _seed(archive_session, year)

    timeline = await get_timeline(
        project_id=1,
        date_from=None,
        date_to=None,
        limit=50,
        db=archive_session,
        current_user=user,
    )
    assert timeline.total == 1
    assert timeline.events[0].title == "Archive entry A"

    response = await export_archive(
        project_id=1,
        format="excel",
        date_from=None,
        date_to=None,
        background_tasks=None,
        db=archive_session,
        current_user=user,
        _=None,
    )
    assert "spreadsheetml" in response.media_type
