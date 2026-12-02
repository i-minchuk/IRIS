"""Direct unit tests for resources WorkloadService."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.resources.service import WorkloadService, _BoundedCache


@pytest.fixture
def svc():
    db = AsyncMock()
    return WorkloadService(db), db


def test_bounded_cache_lru_and_ttl():
    cache = _BoundedCache(max_size=2, ttl_seconds=300)
    cache.set("a", 1)
    cache.set("b", 2)
    assert cache.get("a") == 1
    cache.set("c", 3)
    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3


def test_bounded_cache_ttl_expiry():
    cache = _BoundedCache(max_size=2, ttl_seconds=0)
    cache.set("a", 1)
    assert cache.get("a") is None


def test_generate_week_ranges():
    weeks = WorkloadService._generate_week_ranges(4)
    assert len(weeks) == 4
    assert "label" in weeks[0]


def test_calculate_utilization_status():
    assert WorkloadService._calculate_utilization_status(30) == "free"
    assert WorkloadService._calculate_utilization_status(70) == "busy"
    assert WorkloadService._calculate_utilization_status(110) == "overload"


@pytest.mark.asyncio
async def test_get_team_workload(svc):
    s, db = svc
    repo_mock = MagicMock()
    repo_mock.get_all_users_with_stats = AsyncMock(return_value=[])
    repo_mock.get_active_projects_with_team_size = AsyncMock(return_value=[])
    s.repo = repo_mock
    result = await s.get_team_workload()
    assert result["total_team_size"] == 0
    assert repo_mock.get_all_users_with_stats.awaited


@pytest.mark.asyncio
async def test_get_team_workload_cache(svc):
    s, db = svc
    s._cache.set("workload_team", {"cached": True})
    result = await s.get_team_workload()
    assert result == {"cached": True}
