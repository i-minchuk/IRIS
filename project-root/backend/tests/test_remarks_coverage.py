"""Coverage-focused integration tests for remarks service/router."""

import pytest


def _create_remark(client, title, **extra):
    payload = {
        "project_id": 1,
        "title": title,
        "description": f"Description for {title}",
        "priority": "medium",
        "category": "other",
        "source": "manual",
    }
    payload.update(extra)
    resp = client.post("/api/v1/remarks", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_remark_create_with_tags_assignee_and_filters(client_with_project_db):
    with client_with_project_db as client:
        tag_resp = client.post(
            "/api/v1/remarks/tags", json={"name": "coverage", "color": "#FF5733"}
        )
        assert tag_resp.status_code == 201, tag_resp.text
        tag_id = tag_resp.json()["id"]

        # assignee_id=1 equals author_id, covers _notify_assignee early-return;
        # workflow auto-start runs and either starts a workflow or logs no template.
        remark_id = _create_remark(
            client,
            "Tagged remark",
            priority="high",
            category="design_error",
            source="customer",
            assignee_id=1,
            tag_ids=[tag_id],
        )

        resp = client.get(f"/api/v1/remarks/{remark_id}")
        assert resp.status_code == 200
        assert tag_id in resp.json()["tags"]

        filters = [
            {"project_id": 1},
            {"document_id": 999},
            {"status": ["new"]},
            {"priority": ["high"]},
            {"category": ["design_error"]},
            {"source": ["customer"]},
            {"assignee_id": 1},
            {"author_id": 1},
            {"search_text": "Tagged"},
            {"tag_ids": [tag_id]},
            {"sort_by": "created_at", "sort_order": "asc"},
        ]
        for params in filters:
            resp = client.get("/api/v1/remarks", params=params)
            assert resp.status_code == 200, resp.text
            data = resp.json()
            assert "remarks" in data
            assert "total" in data

        resp = client.get("/api/v1/remarks/statistics", params={"project_id": 1})
        assert resp.status_code == 200
        stats = resp.json()
        assert stats["total"] >= 1
        assert "by_status" in stats

        resp = client.get("/api/v1/remarks/export", params={"project_id": 1})
        assert resp.status_code == 200
        assert "text/csv" in resp.headers.get("content-type", "")


@pytest.mark.asyncio
async def test_remark_lifecycle_actions(client_with_project_db):
    with client_with_project_db as client:
        remark_id = _create_remark(client, "Lifecycle remark", assignee_id=1)

        resp = client.put(
            f"/api/v1/remarks/{remark_id}",
            json={"status": "resolved", "resolution": "Исправлено"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "resolved"

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "reopen", "payload": {}},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["new_status"] == "in_progress"

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "assign", "payload": {"assignee_id": 1}},
        )
        assert resp.status_code == 200, resp.text

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "change_priority", "payload": {"priority": "low"}},
        )
        assert resp.status_code == 200, resp.text

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "defer", "payload": {"due_date": "2025-12-31"}},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["new_status"] == "deferred"

        resp = client.post(
            f"/api/v1/remarks/{remark_id}/actions",
            json={"action": "resolve", "payload": {"resolution": "Fixed via action"}},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["new_status"] == "resolved"

        reject_id = _create_remark(client, "Reject action remark")
        resp = client.post(
            f"/api/v1/remarks/{reject_id}/actions",
            json={"action": "reject", "payload": {}},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["new_status"] == "rejected"

        patch_reject_id = _create_remark(client, "Patch reject remark")
        resp = client.put(
            f"/api/v1/remarks/{patch_reject_id}",
            json={"status": "rejected"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "rejected"

        resp = client.post(
            f"/api/v1/remarks/{patch_reject_id}/actions",
            json={"action": "close", "payload": {}},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["new_status"] == "closed"


@pytest.mark.asyncio
async def test_remark_link_comments_and_tags(client_with_project_db):
    with client_with_project_db as client:
        rid1 = _create_remark(client, "Link source")
        rid2 = _create_remark(client, "Link target")

        resp = client.post(f"/api/v1/remarks/{rid1}/link/{rid2}")
        assert resp.status_code == 200, resp.text
        assert resp.json()["success"] is True

        resp = client.post(
            f"/api/v1/remarks/{rid1}/comments",
            json={"text": "Coverage comment", "is_internal": False},
        )
        assert resp.status_code == 201, resp.text
        comment_id = resp.json()["id"]

        resp = client.delete(f"/api/v1/remarks/{rid1}/comments/{comment_id}")
        assert resp.status_code == 204

        resp = client.post(
            "/api/v1/remarks/tags", json={"name": "crudtag", "color": "#00FF00"}
        )
        assert resp.status_code == 201, resp.text
        tag_id = resp.json()["id"]

        resp = client.get("/api/v1/remarks/tags")
        assert resp.status_code == 200
        assert any(t["id"] == tag_id for t in resp.json())

        resp = client.delete(f"/api/v1/remarks/tags/{tag_id}")
        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_remark_workflow_auto_start_and_resolution(client_with_project_db):
    with client_with_project_db as client:
        # Seed predefined workflow templates (creates default if none exist).
        resp = client.get("/api/v1/workflows/templates")
        assert resp.status_code == 200

        resolve_id = _create_remark(client, "Workflow resolve remark", assignee_id=1)

        # PUT to resolved covers resolution, gamification, and auto-approve if linked.
        resp = client.put(
            f"/api/v1/remarks/{resolve_id}",
            json={"status": "resolved", "resolution": "Auto-approved"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "resolved"

        reject_id = _create_remark(client, "Workflow reject remark", assignee_id=1)

        # PUT to rejected covers auto-reject if a workflow is linked.
        resp = client.put(
            f"/api/v1/remarks/{reject_id}",
            json={"status": "rejected"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "rejected"

        # Manual start-workflow endpoint: workflow is already auto-started,
        # so this exercises the "already started" validation branch.
        manual_id = _create_remark(client, "Manual workflow remark")
        resp = client.post(f"/api/v1/remarks/{manual_id}/start-workflow")
        assert resp.status_code == 400
        assert "already started" in resp.json()["detail"].lower()
