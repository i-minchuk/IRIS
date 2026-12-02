"""Extra integration tests for support router attachments and filters."""

import io

import pytest


def _ticket_payload(title):
    return {
        "title": title,
        "description": "desc",
        "status": "new",
        "priority": "medium",
        "requester": "user1",
    }


@pytest.mark.asyncio
async def test_support_attachment_upload_and_download(client_with_db):
    with client_with_db as client:
        content = b"\x89PNG\r\n\x1a\n" + b"fake image"
        resp = client.post(
            "/api/v1/support/attachments/upload",
            files={"file": ("screenshot.png", io.BytesIO(content), "image/png")},
        )
        assert resp.status_code in (200, 201), resp.text
        stored_name = resp.json()["stored_name"]

        resp = client.get(f"/api/v1/support/attachments/{stored_name}")
        assert resp.status_code == 200
        assert resp.content == content


@pytest.mark.asyncio
async def test_support_ticket_resolved_at_and_filters(client_with_db):
    with client_with_db as client:
        resp = client.post("/api/v1/support/tickets", json=_ticket_payload("Filter"))
        assert resp.status_code == 201, resp.text
        ticket_id = resp.json()["id"]

        resp = client.patch(
            f"/api/v1/support/tickets/{ticket_id}", json={"status": "resolved"}
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["resolved_at"] is not None

        resp = client.get("/api/v1/support/tickets", params={"status": "resolved"})
        assert resp.status_code == 200
        assert any(t["id"] == ticket_id for t in resp.json())


@pytest.mark.asyncio
async def test_support_incident_filters(client_with_db):
    with client_with_db as client:
        resp = client.post(
            "/api/v1/support/incidents",
            json={
                "title": "Incident",
                "description": "oops",
                "severity": "high",
                "status": "open",
                "lead": "admin",
            },
        )
        assert resp.status_code == 201, resp.text
        incident_id = resp.json()["id"]

        resp = client.get("/api/v1/support/incidents", params={"severity": "high"})
        assert resp.status_code == 200
        assert any(i["id"] == incident_id for i in resp.json())


@pytest.mark.asyncio
async def test_support_kb_views_and_filter(client_with_db):
    with client_with_db as client:
        resp = client.post(
            "/api/v1/support/kb/articles",
            json={
                "title": "Article",
                "content": "Body",
                "category": "general",
                "tags": ["t1"],
                "author": "admin",
            },
        )
        assert resp.status_code == 201, resp.text
        article_id = resp.json()["id"]

        resp = client.get(f"/api/v1/support/kb/articles/{article_id}")
        assert resp.status_code == 200
        assert resp.json()["views"] == 1

        resp = client.get("/api/v1/support/kb/articles", params={"category": "general"})
        assert resp.status_code == 200
        assert any(a["id"] == article_id for a in resp.json())
