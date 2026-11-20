# Re-export metrics from monitoring module (single source of truth)
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

from app.modules.monitoring.router import (
    http_request_duration_seconds as http_request_duration,
)
from app.modules.monitoring.router import (
    http_requests_total,
)

__all__ = [
    "get_metrics",
    "http_request_duration",
    "http_requests_total",
    "documents_created",
    "db_connections",
]


def get_metrics():
    from fastapi import Response

    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# Бизнес метрики (unique to this module)
documents_created = Counter("documents_created_total", "Total documents created")
db_connections = Gauge("db_connections", "Active DB connections")
