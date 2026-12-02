"""Integration tests for workflow router and service with real SQLite DB."""

import pytest


def _create_template(client, complete_on_approve=False):
    steps = [
        {
            "id": "step_1",
            "name": "First step",
            "user_ids": [1],
            "assignment_type": "sequential",
            "approval_type": "approve",
            "deadline_hours": 1,
            "auto_transition": {
                "on_approve": "complete" if complete_on_approve else "next"
            },
        }
    ]
    if not complete_on_approve:
        steps.append(
            {
                "id": "step_2",
                "name": "Second step",
                "user_ids": [1],
                "assignment_type": "sequential",
                "approval_type": "approve",
                "deadline_hours": 1,
                "auto_transition": {"on_approve": "complete"},
            }
        )
    resp = client.post(
        "/api/v1/workflows/templates",
        json={
            "name": "Integration Template",
            "code": "integration_test",
            "description": "Test template",
            "steps_schema": steps,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_workflow_template_crud(client_with_admin_db):
    with client_with_admin_db as client:
        template_id = _create_template(client)

        resp = client.get("/api/v1/workflows/templates")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1

        resp = client.get(f"/api/v1/workflows/templates/{template_id}")
        assert resp.status_code == 200

        resp = client.patch(
            f"/api/v1/workflows/templates/{template_id}",
            json={"name": "Updated Template"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Template"

        resp = client.delete(f"/api/v1/workflows/templates/{template_id}")
        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_workflow_lifecycle(client_with_admin_db):
    with client_with_admin_db as client:
        template_id = _create_template(client, complete_on_approve=True)

        resp = client.post(
            "/api/v1/workflows/start",
            json={"template_id": template_id, "project_id": 1},
        )
        assert resp.status_code == 201, resp.text
        instance = resp.json()
        instance_id = instance["id"]
        assert instance["status"] == "running"
        assert len(instance["steps"]) >= 1
        first_step_id = instance["steps"][0]["id"]

        resp = client.get("/api/v1/workflows/instances")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1

        resp = client.get("/api/v1/workflows/my-tasks")
        assert resp.status_code == 200
        assert "tasks" in resp.json()

        resp = client.get("/api/v1/workflows/deadline-overview")
        assert resp.status_code == 200

        resp = client.post(
            f"/api/v1/workflows/steps/{first_step_id}/approve",
            json={"comment": "Approved"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "approved"

        resp = client.get(f"/api/v1/workflows/instances/{instance_id}")
        assert resp.status_code == 200
        assert resp.json()["status"] == "completed"

        resp = client.get(f"/api/v1/workflows/audit/{instance_id}")
        assert resp.status_code == 200
        assert len(resp.json()["logs"]) >= 2


@pytest.mark.asyncio
async def test_workflow_reject_and_delegate(client_with_admin_db):
    with client_with_admin_db as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "delegate@example.com",
                "password": "Password123!",
                "full_name": "Delegate User",
            },
        )
        assert reg.status_code == 200, reg.text
        delegate_id = reg.json()["id"]

        template_id = _create_template(client)
        resp = client.post(
            "/api/v1/workflows/start",
            json={"template_id": template_id, "project_id": 1},
        )
        instance_id = resp.json()["id"]
        first_step_id = resp.json()["steps"][0]["id"]

        resp = client.post(
            f"/api/v1/workflows/steps/{first_step_id}/delegate",
            json={"delegate_to": delegate_id, "reason": "Please review"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "delegated"

        resp = client.post(
            f"/api/v1/workflows/steps/{first_step_id}/reject",
            json={"reason": "Need fixes", "return_to_author": True},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "rejected"

        resp = client.post(f"/api/v1/workflows/instances/{instance_id}/cancel")
        assert resp.status_code == 200
        assert resp.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_workflow_sign_and_comments(client_with_admin_db):
    with client_with_admin_db as client:
        template_id = _create_template(client, complete_on_approve=True)
        resp = client.post(
            "/api/v1/workflows/start",
            json={"template_id": template_id, "project_id": 1},
        )
        first_step_id = resp.json()["steps"][0]["id"]

        resp = client.post(
            f"/api/v1/workflows/steps/{first_step_id}/comments",
            json={"text": "Please check"},
        )
        assert resp.status_code == 201, resp.text

        resp = client.get(f"/api/v1/workflows/steps/{first_step_id}/comments")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

        resp = client.post(
            f"/api/v1/workflows/steps/{first_step_id}/sign",
            json={"comment": "Signed", "ip_address": "127.0.0.1"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "signed_and_approved"
        assert resp.json()["signature_hash"]

        resp = client.get(f"/api/v1/workflows/steps/{first_step_id}/signatures")
        assert resp.status_code == 200
        assert resp.json()["total"] == 1


@pytest.mark.asyncio
async def test_workflow_routing_rules(client_with_admin_db):
    with client_with_admin_db as client:
        template_id = _create_template(client)

        resp = client.get("/api/v1/workflows/routing-rules")
        assert resp.status_code == 200

        resp = client.post(
            "/api/v1/workflows/routing-rules",
            json={
                "name": "Test rule",
                "doc_type": "drawing",
                "discipline": "M",
                "template_id": template_id,
                "priority": 10,
            },
        )
        assert resp.status_code == 201, resp.text
        rule_id = resp.json()["id"]

        resp = client.get(
            "/api/v1/workflows/routing-rules/match",
            params={"doc_type": "drawing", "discipline": "M"},
        )
        assert resp.status_code == 200
        assert resp.json()["matched"] is True

        resp = client.patch(
            f"/api/v1/workflows/routing-rules/{rule_id}",
            json={"priority": 20},
        )
        assert resp.status_code == 200
        assert resp.json()["priority"] == 20

        resp = client.delete(f"/api/v1/workflows/routing-rules/{rule_id}")
        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_workflow_escalation_run(client_with_admin_db):
    with client_with_admin_db as client:
        resp = client.post("/api/v1/workflows/escalation/run")
        assert resp.status_code == 200
        assert "checked" in resp.json()
