from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "iris_tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.documents", "app.tasks.reports", "app.tasks.notifications"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Europe/Moscow",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,
    worker_prefetch_multiplier=1,
    beat_schedule={
        # Проверка дедлайнов согласования документов каждые 15 минут
        # (идемпотентна — флаги в content документа).
        "check-document-deadlines": {
            "task": "app.tasks.documents.check_document_deadlines",
            "schedule": 15 * 60,
        },
    },
)
