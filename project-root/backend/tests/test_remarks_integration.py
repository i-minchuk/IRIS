"""Integration tests for Remarks router with real SQLite DB."""
import pytest


@pytest.mark.asyncio
async def test_remark_crud(client_with_project_db):
    with client_with_project_db as client:
        response = client.post(
            "/api/v1/remarks",
            json={
                "project_id": 1,
                "title": "Test remark",
                "description": "Description",
                "priority": "high",
                "category": "design_error",
                "source": "manual",
            },
        )
        assert response.status_code == 201
        remark_id = response.json()["id"]

        response = client.get("/api/v1/remarks", params={"project_id": 1})
        assert response.status_code == 200
        assert response.json()["total"] >= 1

        response = client.get(f"/api/v1/remarks/{remark_id}")
        assert response.status_code == 200

        response = client.put(
            f"/api/v1/remarks/{remark_id}",
            json={"status": "in_progress", "priority": "critical"},
        )
        assert response.status_code == 200

        response = client.get("/api/v1/remarks/statistics", params={"project_id": 1})
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_remark_actions(client_with_project_db):
    with client_with_project_db as client:
        response = client.post(
            "/api/v1/remarks",
            json={
                "project_id": 1,
                "title": "Action remark",
                "description": "Desc",
                "priority": "medium",
                "category": "customer_request",
                "source": "manual",
            },
        )
        assert response.status_code == 201
        remark_id = response.json()["id"]

        response = client.post(
            f"/api/v1/remarks/{remark_id}/comments",
            json={"text": "Comment text"},
        )
        assert response.status_code == 201

        response = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "resolve", "payload": {}},
        )
        assert response.status_code == 200

        response = client.get(f"/api/v1/remarks/{remark_id}")
        assert response.status_code == 200
        assert response.json()["status"] == "resolved"


@pytest.mark.asyncio
async def test_remark_export(client_with_project_db):
    with client_with_project_db as client:
        response = client.post(
            "/api/v1/remarks",
            json={
                "project_id": 1,
                "title": "Export remark",
                "description": "Desc",
                "priority": "low",
                "category": "other",
                "source": "manual",
            },
        )
        assert response.status_code == 201

        response = client.get("/api/v1/remarks/export", params={"project_id": 1})
        assert response.status_code == 200
        assert "text/csv" in response.headers.get("content-type", "")
