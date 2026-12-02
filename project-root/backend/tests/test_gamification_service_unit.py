"""Direct unit tests for GamificationService."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.gamification.service import GamificationService, calculate_level


def test_calculate_level():
    assert calculate_level(0) == (1, "Новичок", 100)
    assert calculate_level(50) == (1, "Новичок", 100)
    assert calculate_level(100) == (2, "Специалист", 300)
    assert calculate_level(300) == (3, "Профессионал", 600)
    assert calculate_level(1000) == (5, "Мастер", None)


@pytest.fixture
def svc():
    db = MagicMock()
    return GamificationService(db), db


@pytest.mark.asyncio
async def test_get_profile(svc):
    s, db = svc
    s.event_repo.get_user_score = AsyncMock(return_value=150)
    s.badge_repo.get_user_badges = AsyncMock(return_value=[])
    s.get_workflow_stats = AsyncMock(return_value={})
    profile = await s.get_profile(1)
    assert profile["score"] == 150
    assert profile["level"] == 2


@pytest.mark.asyncio
async def test_get_leaderboard(svc):
    s, db = svc
    s.event_repo.get_all_users_scores = AsyncMock(
        return_value=[{"user_id": 1, "score": 10}]
    )
    board = await s.get_leaderboard()
    assert board[0]["rank"] == 1


@pytest.mark.asyncio
async def test_award_event_existing_metric(svc):
    s, db = svc
    metric = MagicMock()
    metric.total_points = 10
    metric.xp = 5
    s.event_repo.create = AsyncMock()
    s.metric_repo.get_by_user = AsyncMock(return_value=metric)
    s.metric_repo.create_or_update = AsyncMock()
    event = await s.award_event(1, "test", points=5, xp=5)
    assert event is not None
    s.metric_repo.create_or_update.assert_awaited_with(
        1, total_points=15, xp=10
    )


@pytest.mark.asyncio
async def test_award_event_new_metric(svc):
    s, db = svc
    s.event_repo.create = AsyncMock()
    s.metric_repo.get_by_user = AsyncMock(return_value=None)
    s.metric_repo.create_or_update = AsyncMock()
    event = await s.award_event(1, "test", points=5, xp=5)
    assert event is not None
    s.metric_repo.create_or_update.assert_awaited_with(
        1, total_points=5, xp=5
    )
