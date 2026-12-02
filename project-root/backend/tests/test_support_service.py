"""Integration tests for support router."""

import pytest


@pytest.fixture(scope="module")
def support_db(client_with_project_db):
    return client_with_project_db


def test_ticket_crud(support_db):
    create_resp = support_db.post(
        "/api/v1/support/tickets",
        json={
            "title": "Test ticket",
            "description": "problem",
            "requester": "user@example.com",
            "priority": "high",
            "category": "bug",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    ticket_id = create_resp.json()["id"]

    list_resp = support_db.get("/api/v1/support/tickets")
    assert list_resp.status_code == 200, list_resp.text
    assert any(t["id"] == ticket_id for t in list_resp.json())

    get_resp = support_db.get(f"/api/v1/support/tickets/{ticket_id}")
    assert get_resp.status_code == 200, get_resp.text
    assert get_resp.json()["title"] == "Test ticket"

    update_resp = support_db.patch(
        f"/api/v1/support/tickets/{ticket_id}", json={"status": "resolved"}
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["status"] == "resolved"

    archive_resp = support_db.post(f"/api/v1/support/tickets/{ticket_id}/archive")
    assert archive_resp.status_code == 200, archive_resp.text
    assert archive_resp.json()["archived_at"] is not None


def test_incident_crud(support_db):
    create_resp = support_db.post(
        "/api/v1/support/incidents",
        json={
            "title": "Test incident",
            "description": "outage",
            "severity": "p1_critical",
            "status": "detected",
            "lead": "admin@example.com",
            "affected_systems": ["api"],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    incident_id = create_resp.json()["id"]

    list_resp = support_db.get("/api/v1/support/incidents")
    assert list_resp.status_code == 200, list_resp.text
    assert any(i["id"] == incident_id for i in list_resp.json())

    update_resp = support_db.patch(
        f"/api/v1/support/incidents/{incident_id}", json={"status": "resolved"}
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["status"] == "resolved"


def test_kb_article_crud(support_db):
    create_resp = support_db.post(
        "/api/v1/support/kb/articles",
        json={
            "title": "Test article",
            "category": "howto",
            "content": "do this",
            "author": "admin@example.com",
            "tags": ["test"],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    article_id = create_resp.json()["id"]

    list_resp = support_db.get("/api/v1/support/kb/articles")
    assert list_resp.status_code == 200, list_resp.text
    assert any(a["id"] == article_id for a in list_resp.json())

    update_resp = support_db.patch(
        f"/api/v1/support/kb/articles/{article_id}", json={"content": "updated"}
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["content"] == "updated"

    delete_resp = support_db.delete(f"/api/v1/support/kb/articles/{article_id}")
    assert delete_resp.status_code == 204, delete_resp.text
