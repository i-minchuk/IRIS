"""Integration tests for small CRUD routers with real SQLite DB."""
from datetime import date, datetime, timezone

import pytest


@pytest.mark.asyncio
async def test_calendar_events(client_with_db):
    with client_with_db as client:
        response = client.get("/api/v1/calendar/events")
        assert response.status_code == 200

        response = client.post(
            "/api/v1/calendar/events",
            json={"title": "Meeting", "date": str(date.today()), "type": "personal"},
        )
        assert response.status_code == 201
        event_id = int(response.json()["id"].replace("user-", ""))

        response = client.get("/api/v1/calendar/events")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.delete(f"/api/v1/calendar/events/{event_id}")
        assert response.status_code == 200

        response = client.get("/api/v1/calendar/birthdays")
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_time_tracking(client_with_db):
    with client_with_db as client:
        response = client.post(
            "/api/v1/time-tracking/sessions/start",
            json={"document_id": None, "project_id": None},
        )
        assert response.status_code == 200

        response = client.get("/api/v1/time-tracking/sessions")
        assert response.status_code == 200
        assert response.json()["total"] == 1

        response = client.get("/api/v1/time-tracking/analytics/employee/1")
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_variables(client_with_db):
    with client_with_db as client:
        response = client.post(
            "/api/v1/variables",
            json={"key": "var1", "value": "42", "scope": "global"},
        )
        assert response.status_code == 200
        var_id = response.json()["id"]

        response = client.get("/api/v1/variables")
        assert response.status_code == 200
        assert response.json()["total"] == 1

        response = client.patch(
            f"/api/v1/variables/{var_id}",
            json={"value": "99", "reason": "updated"},
        )
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_tasks(client_with_db):
    with client_with_db as client:
        response = client.post(
            "/api/v1/tasks",
            json={"title": "Task 1", "description": "Do it", "status": "new", "priority": "normal", "type": "production"},
        )
        assert response.status_code == 201
        task_id = response.json()["id"]

        response = client.get("/api/v1/tasks")
        assert response.status_code == 200
        assert response.json()["total"] == 1

        response = client.get(f"/api/v1/tasks/{task_id}")
        assert response.status_code == 200

        response = client.get("/api/v1/tasks/statistics")
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_employees(client_with_db):
    with client_with_db as client:
        response = client.get("/api/v1/employees/directory")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get("/api/v1/employees")
        assert response.status_code == 200
        assert len(response.json()) == 0

        response = client.get("/api/v1/employees/1")
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_releases(client_with_db):
    with client_with_db as client:
        response = client.post(
            "/api/v1/releases",
            json={"version": "1.0.0", "name": "Release 1", "branch": "main", "status": "planning"},
        )
        assert response.status_code == 201
        release_id = response.json()["id"]

        response = client.get("/api/v1/releases")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/releases/{release_id}")
        assert response.status_code == 200

        response = client.patch(
            f"/api/v1/releases/{release_id}",
            json={"status": "development"},
        )
        assert response.status_code == 200
