"""Integration tests covering task service and router branches."""

from datetime import datetime, timedelta, timezone

import pytest


@pytest.fixture(scope="module")
def task_db(client_with_project_db):
    return client_with_project_db


@pytest.fixture(scope="module")
def second_user(task_db):
    resp = task_db.post(
        "/api/v1/auth/register",
        json={
            "email": "assignee@example.com",
            "username": "assignee",
            "password": "assignee123",
            "full_name": "Assignee User",
        },
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"]


@pytest.fixture(scope="module")
def sample_document(task_db):
    resp = task_db.post(
        "/api/v1/documents",
        json={
            "name": "Coverage Test Document",
            "number": "CTD-001",
            "project_id": 1,
            "doc_type": "specification",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _task_payload(**kwargs):
    payload = {
        "title": "Coverage task",
        "description": "branch coverage task",
        "project_id": 1,
        "type": "production",
        "priority": "normal",
        "assignee_id": 1,
    }
    payload.update(kwargs)
    return payload


def _create_task(task_db, **kwargs):
    resp = task_db.post("/api/v1/tasks", json=_task_payload(**kwargs))
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_list_tasks_with_filters(task_db, second_user, sample_document):
    due = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
    title = "Filtered task alpha"
    task_id = _create_task(
        task_db,
        title=title,
        assignee_id=second_user,
        status="new",
        type="document",
        priority="high",
        document_id=sample_document,
        work_center_id=999,
        due_date=due.isoformat(),
    )

    resp = task_db.get("/api/v1/tasks", params={"project_id": 1})
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1

    resp = task_db.get("/api/v1/tasks", params={"assignee_id": second_user})
    assert resp.status_code == 200
    assert any(t["id"] == task_id for t in resp.json()["items"])

    resp = task_db.get("/api/v1/tasks", params={"status": "new"})
    assert resp.status_code == 200
    assert any(t["id"] == task_id for t in resp.json()["items"])

    resp = task_db.get("/api/v1/tasks", params={"type": "document"})
    assert resp.status_code == 200
    assert any(t["id"] == task_id for t in resp.json()["items"])

    resp = task_db.get("/api/v1/tasks", params={"priority": "high"})
    assert resp.status_code == 200
    assert any(t["id"] == task_id for t in resp.json()["items"])

    resp = task_db.get("/api/v1/tasks", params={"work_center_id": 999})
    assert resp.status_code == 200
    assert any(t["id"] == task_id for t in resp.json()["items"])

    resp = task_db.get(
        "/api/v1/tasks",
        params={
            "due_date_from": (due - timedelta(days=1)).date().isoformat(),
            "due_date_to": (due + timedelta(days=1)).date().isoformat(),
        },
    )
    assert resp.status_code == 200
    assert any(t["id"] == task_id for t in resp.json()["items"])

    resp = task_db.get("/api/v1/tasks", params={"search": "alpha"})
    assert resp.status_code == 200
    assert any(t["id"] == task_id for t in resp.json()["items"])

    resp = task_db.get("/api/v1/tasks", params={"page": 1, "page_size": 5})
    assert resp.status_code == 200
    assert resp.json()["page_size"] == 5


def test_list_tasks_overdue_only(task_db):
    overdue_due = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    task_id = _create_task(
        task_db,
        title="Overdue coverage task",
        due_date=overdue_due,
        status="new",
    )

    resp = task_db.get("/api/v1/tasks", params={"overdue_only": "true"})
    assert resp.status_code == 200
    assert any(t["id"] == task_id for t in resp.json()["items"])


def test_task_statistics_global_and_project(task_db):
    _create_task(task_db, title="Stat task one")
    _create_task(task_db, title="Stat task two", priority="critical")

    resp = task_db.get("/api/v1/tasks/statistics")
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "by_status" in data
    assert "by_priority" in data
    assert "by_type" in data
    assert "overdue_count" in data
    assert "assignee_load" in data

    resp = task_db.get("/api/v1/tasks/statistics", params={"project_id": 1})
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1


def test_start_stop_and_time_tracking(task_db):
    task_id = _create_task(task_db, title="Timer coverage task")

    start_resp = task_db.post(f"/api/v1/tasks/{task_id}/start")
    assert start_resp.status_code == 200, start_resp.text
    assert start_resp.json()["status"] == "in_progress"

    stop_resp = task_db.post(f"/api/v1/tasks/{task_id}/stop")
    assert stop_resp.status_code == 200, stop_resp.text
    assert stop_resp.json()["actual_hours"] is not None

    time_resp = task_db.get(f"/api/v1/tasks/{task_id}/time")
    assert time_resp.status_code == 200
    assert time_resp.json()["total_seconds"] >= 0


def test_task_type_document_sync(task_db, sample_document):
    task_id = _create_task(
        task_db,
        title="Document coverage task",
        type="document",
        document_id=sample_document,
    )

    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "in_progress"},
    )
    assert resp.status_code == 200, resp.text

    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "on_hold"},
    )
    assert resp.status_code == 200, resp.text

    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "done", "percent_complete": 100},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "done"


def test_task_type_approval_and_review_sync(task_db, sample_document):
    approval_id = _create_task(
        task_db,
        title="Approval coverage task",
        type="approval",
        document_id=sample_document,
    )
    review_id = _create_task(
        task_db,
        title="Review coverage task",
        type="review",
        document_id=sample_document,
    )

    for task_id in (approval_id, review_id):
        resp = task_db.patch(
            f"/api/v1/tasks/{task_id}/status",
            json={"status": "in_progress"},
        )
        assert resp.status_code == 200, resp.text

        resp = task_db.patch(
            f"/api/v1/tasks/{task_id}/status",
            json={"status": "done", "percent_complete": 100},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "done"


def test_task_type_production_without_operation(task_db):
    task_id = _create_task(
        task_db,
        title="Production coverage task",
        type="production",
    )

    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "in_progress"},
    )
    assert resp.status_code == 200, resp.text

    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "done", "percent_complete": 100},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "done"


def test_task_document_overdue_sync(task_db, sample_document):
    overdue_due = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    task_id = _create_task(
        task_db,
        title="Document overdue coverage task",
        type="document",
        document_id=sample_document,
        due_date=overdue_due,
    )

    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "in_progress"},
    )
    assert resp.status_code == 200, resp.text


def test_update_assignee_triggers_notification(task_db, second_user):
    task_id = _create_task(
        task_db,
        title="Assignee coverage task",
        assignee_id=1,
    )

    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}",
        json={"assignee_id": second_user},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["assignee_id"] == second_user


def test_delete_task(task_db):
    task_id = _create_task(task_db, title="Delete coverage task")

    resp = task_db.delete(f"/api/v1/tasks/{task_id}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["ok"] is True

    resp = task_db.get(f"/api/v1/tasks/{task_id}")
    assert resp.status_code == 404


def test_recommendations_endpoint(task_db, monkeypatch):
    # Без ключа эндпоинт возвращает пустой список, не обращаясь к OpenAI
    # (в CI OPENAI_API_KEY задан в env — иначе тест ушёл бы в сеть).
    from app.core.config import settings

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "", raising=False)
    resp = task_db.get("/api/v1/tasks/recommendations")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
