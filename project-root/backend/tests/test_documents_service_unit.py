"""Direct unit tests for DocumentService helpers."""

from datetime import datetime, timezone

import pytest

from app.modules.documents.service import business_hours_between


def test_business_hours_between_same_day():
    start = datetime(2025, 1, 6, 10, 0, tzinfo=timezone.utc)  # Monday
    end = datetime(2025, 1, 6, 12, 0, tzinfo=timezone.utc)
    hours = business_hours_between(start, end)
    assert hours == 2.0


def test_business_hours_between_weekend():
    start = datetime(2025, 1, 4, 10, 0, tzinfo=timezone.utc)  # Saturday
    end = datetime(2025, 1, 5, 12, 0, tzinfo=timezone.utc)  # Sunday
    hours = business_hours_between(start, end)
    assert hours == 0.0


def test_business_hours_between_end_before_start():
    start = datetime(2025, 1, 6, 10, 0, tzinfo=timezone.utc)
    end = datetime(2025, 1, 6, 8, 0, tzinfo=timezone.utc)
    assert business_hours_between(start, end) == 0.0
