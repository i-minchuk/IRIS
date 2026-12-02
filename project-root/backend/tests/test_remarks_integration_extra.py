"""Extra integration tests for remarks service actions and tags."""

import pytest


def _create_remark(client, title="Extra remark"):
    resp = client.post(
        "/api/v1/remarks",
        json={
            "project_id": 1,
            "title": title,
            "description": "Desc",
            "priority": "medium",
            "category": "other",
            "source": "manual",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_remark_tags(client_with_project_db):
    with client_with_project_db as client:
        resp = client.post(
            "/api/v1/remarks/tags", json={"name": "urgent", "color": "#FF0000"}
        )
        assert resp.status_code == 201, resp.text
        tag_id = resp.json()["id"]

        resp = client.get("/api/v1/remarks/tags")
        assert resp.status_code == 200
        assert any(t["id"] == tag_id for t in resp.json())

        resp = client.delete(f"/api/v1/remarks/tags/{tag_id}")
        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_remark_actions(client_with_project_db):
    with client_with_project_db as client:
        remark_id = _create_remark(client)

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "assign", "payload": {"assignee_id": 1}},
        )
        assert resp.status_code == 200, resp.text

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "resolve", "payload": {"resolution": "Fixed"}},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["new_status"] == "resolved"

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "reopen", "payload": {}},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["new_status"] == "in_progress"

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "close", "payload": {}},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["new_status"] == "closed"


@pytest.mark.asyncio
async def test_remark_comments_and_delete(client_with_project_db):
    with client_with_project_db as client:
        remark_id = _create_remark(client)

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/comments",
            json={"text": "First comment"},
        )
        assert resp.status_code == 201, resp.text
        comment_id = resp.json()["id"]

        resp = client.delete(f"/api/v1/remarks/{remark_id}/comments/{comment_id}")
        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_remark_link_and_filters(client_with_project_db):
    with client_with_project_db as client:
        rid1 = _create_remark(client, "First")
        rid2 = _create_remark(client, "Second")

        resp = client.post(f"/api/v1/remarks/{rid1}/link/{rid2}")
        assert resp.status_code == 200, resp.text
        assert resp.json()["success"] is True

        resp = client.get(
            "/api/v1/remarks",
            params={"status": ["new"], "priority": ["medium"]},
        )
        assert resp.status_code == 200
        assert resp.json()["total"] >= 2


@pytest.mark.asyncio
async def test_remark_update_with_resolution(client_with_project_db):
    with client_with_project_db as client:
        remark_id = _create_remark(client)

        resp = client.put(
            f"/api/v1/remarks/{remark_id}",
            json={
                "status": "resolved",
                "resolution": "Исправлено",
                "assignee_id": 1,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["status"] == "resolved"
        assert data["resolution"] == "Исправлено"
