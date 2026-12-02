"""Integration tests for tasks router and service."""

import pytest


@pytest.fixture(scope="module")
def tasks_db(client_with_project_db):
    return client_with_project_db


def test_task_lifecycle(tasks_db):
    create_resp = tasks_db.post(
        "/api/v1/tasks",
        json={
            "title": "Integration task",
            "description": "test",
            "project_id": 1,
            "type": "document",
            "priority": "high",
            "assignee_id": 1,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    task_id = create_resp.json()["id"]

    list_resp = tasks_db.get("/api/v1/tasks")
    assert list_resp.status_code == 200, list_resp.text
    assert any(t["id"] == task_id for t in list_resp.json()["items"])

    get_resp = tasks_db.get(f"/api/v1/tasks/{task_id}")
    assert get_resp.status_code == 200, get_resp.text
    assert get_resp.json()["title"] == "Integration task"

    patch_resp = tasks_db.patch(
        f"/api/v1/tasks/{task_id}", json={"title": "Updated task"}
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["title"] == "Updated task"

    status_resp = tasks_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "in_progress", "percent_complete": 30},
    )
    assert status_resp.status_code == 200, status_resp.text
    assert status_resp.json()["status"] == "in_progress"

    time_resp = tasks_db.get(f"/api/v1/tasks/{task_id}/time")
    assert time_resp.status_code == 200, time_resp.text
    assert "total_seconds" in time_resp.json()

    status_done_resp = tasks_db.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "done", "percent_complete": 100},
    )
    assert status_done_resp.status_code == 200, status_done_resp.text
    assert status_done_resp.json()["status"] == "done"

    stats_resp = tasks_db.get("/api/v1/tasks/statistics")
    assert stats_resp.status_code == 200, stats_resp.text
    assert stats_resp.json()["total"] >= 1

    del_resp = tasks_db.delete(f"/api/v1/tasks/{task_id}")
    assert del_resp.status_code == 200, del_resp.text
    assert del_resp.json()["ok"] is True
