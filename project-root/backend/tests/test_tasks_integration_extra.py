"""Extra integration tests for task service sync and time tracking."""

import pytest


def _create_document(client):
    resp = client.post(
        "/api/v1/documents",
        json={
            "name": "Task Test Doc",
            "number": "TTD-001",
            "project_id": 1,
            "doc_type": "drawing",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _create_task(client, **kwargs):
    payload = {
        "title": "Extra task",
        "description": "test",
        "project_id": 1,
        "type": "production",
        "priority": "normal",
        "assignee_id": 1,
    }
    payload.update(kwargs)
    resp = client.post("/api/v1/tasks", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_task_document_sync(client_with_project_db):
    with client_with_project_db as client:
        doc_id = _create_document(client)
        task_id = _create_task(client, type="document", document_id=doc_id)

        resp = client.patch(
            f"/api/v1/tasks/{task_id}/status",
            json={"status": "in_progress"},
        )
        assert resp.status_code == 200, resp.text

        resp = client.patch(
            f"/api/v1/tasks/{task_id}/status",
            json={"status": "done", "percent_complete": 100},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "done"

        resp = client.get(f"/api/v1/tasks/{task_id}/time")
        assert resp.status_code == 200
        assert "total_seconds" in resp.json()


@pytest.mark.asyncio
async def test_task_filters_and_statistics(client_with_project_db):
    with client_with_project_db as client:
        _create_task(client, title="Searchable task", status="todo")

        resp = client.get("/api/v1/tasks", params={"search": "Searchable"})
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1

        resp = client.get("/api/v1/tasks/statistics")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1


@pytest.mark.asyncio
async def test_task_update_and_delete(client_with_project_db):
    with client_with_project_db as client:
        task_id = _create_task(client)

        resp = client.patch(
            f"/api/v1/tasks/{task_id}",
            json={"title": "Updated title", "priority": "high"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["title"] == "Updated title"

        resp = client.delete(f"/api/v1/tasks/{task_id}")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
