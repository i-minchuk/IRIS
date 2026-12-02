"""Integration tests for tasks router."""


import pytest


@pytest.fixture(scope="module")
def task_db(client_with_project_db):
    return client_with_project_db


def _task_payload(title: str, assignee_id: int = 1):
    return {
        "title": title,
        "description": "test task",
        "type": "production",
        "priority": "normal",
        "assignee_id": assignee_id,
        "project_id": 1,
        "estimated_hours": 5.0,
    }


def test_list_tasks_empty(task_db):
    resp = task_db.get("/api/v1/tasks")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["items"] == []


def test_create_task(task_db):
    resp = task_db.post("/api/v1/tasks", json=_task_payload("First task"))
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["title"] == "First task"
    assert data["status"] == "new"


def test_get_task(task_db):
    create_resp = task_db.post("/api/v1/tasks", json=_task_payload("Get task"))
    task_id = create_resp.json()["id"]
    resp = task_db.get(f"/api/v1/tasks/{task_id}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["title"] == "Get task"


def test_update_task(task_db):
    create_resp = task_db.post("/api/v1/tasks", json=_task_payload("Update task"))
    task_id = create_resp.json()["id"]
    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}", json={"title": "Updated task", "priority": "high"}
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["title"] == "Updated task"
    assert data["priority"] == "high"


def test_update_task_status(task_db):
    create_resp = task_db.post("/api/v1/tasks", json=_task_payload("Status task"))
    task_id = create_resp.json()["id"]
    resp = task_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "in_progress", "percent_complete": 50},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "in_progress"


def test_start_and_stop_task(task_db):
    create_resp = task_db.post("/api/v1/tasks", json=_task_payload("Timer task"))
    task_id = create_resp.json()["id"]
    start_resp = task_db.post(f"/api/v1/tasks/{task_id}/start")
    assert start_resp.status_code == 200, start_resp.text
    assert start_resp.json()["status"] == "in_progress"

    stop_resp = task_db.post(f"/api/v1/tasks/{task_id}/stop")
    assert stop_resp.status_code == 200, stop_resp.text
    data = stop_resp.json()
    assert data["status"] == "in_progress"
    assert data["actual_hours"] is not None


def test_task_time(task_db):
    create_resp = task_db.post("/api/v1/tasks", json=_task_payload("Time task"))
    task_id = create_resp.json()["id"]
    task_db.post(f"/api/v1/tasks/{task_id}/start")
    task_db.post(f"/api/v1/tasks/{task_id}/stop")
    resp = task_db.get(f"/api/v1/tasks/{task_id}/time")
    assert resp.status_code == 200, resp.text
    assert "total_seconds" in resp.json()


def test_task_statistics(task_db):
    task_db.post("/api/v1/tasks", json=_task_payload("Stat task"))
    resp = task_db.get("/api/v1/tasks/statistics")
    assert resp.status_code == 200, resp.text
    assert "total" in resp.json()


def test_delete_task(task_db):
    create_resp = task_db.post("/api/v1/tasks", json=_task_payload("Delete task"))
    task_id = create_resp.json()["id"]
    resp = task_db.delete(f"/api/v1/tasks/{task_id}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["ok"] is True
