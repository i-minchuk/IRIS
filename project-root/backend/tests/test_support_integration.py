"""Integration tests for support router with real SQLite DB."""
import pytest


@pytest.mark.asyncio
async def test_support_ticket_crud(client_with_db):
    with client_with_db as client:
        # create
        response = client.post(
            "/api/v1/support/tickets",
            json={"title": "Test ticket", "description": "Details", "priority": "high", "status": "open", "requester": "user1"},
        )
        assert response.status_code == 201
        ticket_id = response.json()["id"]

        # list
        response = client.get("/api/v1/support/tickets")
        assert response.status_code == 200
        assert len(response.json()) == 1

        # get
        response = client.get(f"/api/v1/support/tickets/{ticket_id}")
        assert response.status_code == 200
        assert response.json()["title"] == "Test ticket"

        # update
        response = client.patch(
            f"/api/v1/support/tickets/{ticket_id}",
            json={"status": "resolved"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "resolved"
        assert response.json()["resolved_at"] is not None

        # archive
        response = client.post(f"/api/v1/support/tickets/{ticket_id}/archive")
        assert response.status_code == 200
        assert response.json()["archived_at"] is not None

        # unarchive
        response = client.post(f"/api/v1/support/tickets/{ticket_id}/unarchive")
        assert response.status_code == 200
        assert response.json()["archived_at"] is None

        # delete
        response = client.delete(f"/api/v1/support/tickets/{ticket_id}")
        assert response.status_code == 204

        response = client.get(f"/api/v1/support/tickets/{ticket_id}")
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_support_incident_crud(client_with_db):
    with client_with_db as client:
        response = client.post(
            "/api/v1/support/incidents",
            json={"title": "Incident", "description": "oops", "severity": "high", "status": "open", "lead": "admin"},
        )
        assert response.status_code == 201
        incident_id = response.json()["id"]

        response = client.get("/api/v1/support/incidents")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/support/incidents/{incident_id}")
        assert response.status_code == 200

        response = client.patch(
            f"/api/v1/support/incidents/{incident_id}",
            json={"status": "resolved"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "resolved"

        response = client.delete(f"/api/v1/support/incidents/{incident_id}")
        assert response.status_code == 204


@pytest.mark.asyncio
async def test_support_kb_crud(client_with_db):
    with client_with_db as client:
        response = client.post(
            "/api/v1/support/kb/articles",
            json={"title": "Article", "content": "Body", "category": "general", "tags": ["t1"], "author": "admin"},
        )
        assert response.status_code == 201
        article_id = response.json()["id"]

        response = client.get("/api/v1/support/kb/articles")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/support/kb/articles/{article_id}")
        assert response.status_code == 200

        response = client.patch(
            f"/api/v1/support/kb/articles/{article_id}",
            json={"title": "Updated"},
        )
        assert response.status_code == 200
        assert response.json()["title"] == "Updated"

        response = client.delete(f"/api/v1/support/kb/articles/{article_id}")
        assert response.status_code == 204


@pytest.mark.asyncio
async def test_support_ticket_filters(client_with_db):
    with client_with_db as client:
        response = client.post(
            "/api/v1/support/tickets",
            json={"title": "Filter ticket", "description": "x", "priority": "low", "status": "open", "requester": "user1"},
        )
        assert response.status_code == 201

        response = client.get("/api/v1/support/tickets?status=open")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get("/api/v1/support/tickets?priority=low")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get("/api/v1/support/tickets?archived=true")
        assert response.status_code == 200
        assert len(response.json()) == 0
