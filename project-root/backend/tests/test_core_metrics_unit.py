"""Unit tests for core metrics helper."""

from app.core.metrics import get_metrics


def test_get_metrics():
    resp = get_metrics()
    assert resp.status_code == 200
    assert resp.media_type is not None
