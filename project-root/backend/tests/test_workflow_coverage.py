"""Coverage-focused integration tests for workflow router and service."""

import pytest


@pytest.fixture(scope="module")
def workflow_db(client_with_project_db):
    """Re-use the project-scoped TestClient for workflow tests."""
    return client_with_project_db


def _tpl_payload(code: str, steps_schema=None):
    if steps_schema is None:
        steps_schema = [
            {
                "id": "step_1",
                "name": "First step",
                "user_ids": [1],
                "assignment_type": "sequential",
                "approval_type": "approve",
                "deadline_hours": 24,
                "auto_transition": {"on_approve": "next"},
            },
            {
                "id": "step_2",
                "name": "Final step",
                "user_ids": [1],
                "assignment_type": "sequential",
                "approval_type": "approve",
                "deadline_hours": 24,
                "auto_transition": {"on_approve": "complete"},
            },
        ]
    return {
        "name": f"Test {code}",
        "code": code,
        "description": "test template",
        "steps_schema": steps_schema,
        "is_default": False,
    }


def _create_template(client, code, steps_schema=None):
    resp = client.post(
        "/api/v1/workflows/templates", json=_tpl_payload(code, steps_schema)
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _start_instance(client, template_id, document_id, project_id=1):
    resp = client.post(
        "/api/v1/workflows/start",
        json={
            "template_id": template_id,
            "document_id": document_id,
            "document_name": f"Doc {document_id}",
            "project_id": project_id,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_predefined_templates(workflow_db):
    resp = workflow_db.get("/api/v1/workflows/templates/predefined")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert isinstance(data, list)
    assert any(t["code"] == "standard" for t in data)


def test_duplicate_template_code(workflow_db):
    code = "duplicate_test"
    _create_template(workflow_db, code)
    resp = workflow_db.post("/api/v1/workflows/templates", json=_tpl_payload(code))
    assert resp.status_code == 400, resp.text
    assert "already exists" in resp.json()["detail"]


def test_instance_filters_and_document_instances(workflow_db):
    tpl_id = _create_template(workflow_db, "filters")
    instance = _start_instance(workflow_db, tpl_id, 101)
    inst_id = instance["id"]

    resp = workflow_db.get("/api/v1/workflows/instances?status=running")
    assert resp.status_code == 200, resp.text
    assert any(i["id"] == inst_id for i in resp.json()["instances"])

    resp = workflow_db.get(f"/api/v1/workflows/instances?document_id={101}")
    assert resp.status_code == 200, resp.text
    assert any(i["id"] == inst_id for i in resp.json()["instances"])

    resp = workflow_db.get("/api/v1/workflows/instances?project_id=1")
    assert resp.status_code == 200, resp.text
    assert any(i["id"] == inst_id for i in resp.json()["instances"])

    resp = workflow_db.get("/api/v1/workflows/instances?my_tasks=true")
    assert resp.status_code == 200, resp.text
    assert any(i["id"] == inst_id for i in resp.json()["instances"])

    resp = workflow_db.get("/api/v1/workflows/instances/document/101")
    assert resp.status_code == 200, resp.text
    assert any(i["id"] == inst_id for i in resp.json())

    resp = workflow_db.get(f"/api/v1/workflows/instances/{inst_id}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["id"] == inst_id


def test_auto_transition_completion_path(workflow_db):
    tpl_id = _create_template(workflow_db, "autocomplete")
    instance = _start_instance(workflow_db, tpl_id, 102)
    first_step_id = instance["steps"][0]["id"]
    second_step_id = instance["steps"][1]["id"]

    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{first_step_id}/approve", json={"comment": "ok"}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["next_step"]["id"] == second_step_id

    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{second_step_id}/approve", json={"comment": "done"}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["workflow_completed"] is True

    resp = workflow_db.get(f"/api/v1/workflows/instances/{instance['id']}")
    assert resp.json()["status"] == "completed"


def test_reject_without_return_and_reapprove(workflow_db):
    tpl_id = _create_template(workflow_db, "reject_noreturn")
    instance = _start_instance(workflow_db, tpl_id, 103)
    step_id = instance["steps"][0]["id"]

    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/reject",
        json={"reason": "needs rework", "return_to_author": False},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "rejected"

    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/approve", json={"comment": "fixed"}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"


def test_delegate_step_to_another_user(workflow_db):
    reg = workflow_db.post(
        "/api/v1/auth/register",
        json={
            "email": "delegate2@example.com",
            "password": "Password123!",
            "full_name": "Delegate User",
        },
    )
    assert reg.status_code == 200, reg.text
    delegate_id = reg.json()["id"]

    tpl_id = _create_template(workflow_db, "delegate_user")
    instance = _start_instance(workflow_db, tpl_id, 104)
    step_id = instance["steps"][0]["id"]

    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/delegate",
        json={"delegate_to": delegate_id, "reason": "hand over"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["delegate_to"] == delegate_id


def test_sign_approve_and_list_signatures(workflow_db):
    tpl_id = _create_template(workflow_db, "sign_approve")
    instance = _start_instance(workflow_db, tpl_id, 105)
    step_id = instance["steps"][0]["id"]

    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/sign",
        json={"comment": "signed", "ip_address": "127.0.0.1"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "signed_and_approved"
    assert resp.json()["signature_hash"]

    resp = workflow_db.get(f"/api/v1/workflows/steps/{step_id}/signatures")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["total"] == 1
    assert data["signatures"][0]["step_id"] == step_id


def test_create_comment_with_page_and_coordinates(workflow_db):
    tpl_id = _create_template(workflow_db, "comment_geo")
    instance = _start_instance(workflow_db, tpl_id, 106)
    step_id = instance["steps"][0]["id"]

    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/comments",
        json={
            "text": "mark here",
            "page_number": 3,
            "coordinates": {"x": 10, "y": 20, "width": 100, "height": 50},
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["page_number"] == 3
    assert data["coordinates"]["x"] == 10


def test_routing_rules_crud_and_match(workflow_db):
    tpl_id = _create_template(workflow_db, "routing_tpl")

    resp = workflow_db.post(
        "/api/v1/workflows/routing-rules",
        json={
            "name": "Drawing rule",
            "project_id": 1,
            "doc_type": "drawing",
            "discipline": "M",
            "template_id": tpl_id,
            "priority": 10,
        },
    )
    assert resp.status_code == 201, resp.text
    rule_id = resp.json()["id"]

    resp = workflow_db.get("/api/v1/workflows/routing-rules")
    assert resp.status_code == 200, resp.text
    assert any(r["id"] == rule_id for r in resp.json())

    resp = workflow_db.patch(
        f"/api/v1/workflows/routing-rules/{rule_id}", json={"priority": 20}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["priority"] == 20

    resp = workflow_db.get(
        "/api/v1/workflows/routing-rules/match",
        params={"project_id": 1, "doc_type": "drawing", "discipline": "M"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["matched"] is True
    assert data["template_id"] == tpl_id

    resp = workflow_db.delete(f"/api/v1/workflows/routing-rules/{rule_id}")
    assert resp.status_code == 204, resp.text


def test_escalation_run_and_deadline_endpoints(workflow_db):
    steps = [
        {
            "id": "step_1",
            "name": "Urgent step",
            "user_ids": [1],
            "assignment_type": "sequential",
            "approval_type": "approve",
            "deadline_hours": 1,
            "auto_transition": {"on_approve": "complete"},
        }
    ]
    tpl_id = _create_template(workflow_db, "escalation", steps_schema=steps)
    _start_instance(workflow_db, tpl_id, 107)

    resp = workflow_db.post("/api/v1/workflows/escalation/run")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "checked" in data
    assert "escalated" in data
    assert "reminded" in data

    resp = workflow_db.get("/api/v1/workflows/my-tasks")
    assert resp.status_code == 200, resp.text
    assert isinstance(resp.json()["tasks"], list)

    resp = workflow_db.get("/api/v1/workflows/deadline-overview")
    assert resp.status_code == 200, resp.text
    assert resp.json()["total"] >= 1


def test_admin_cancels_workflow(workflow_db):
    tpl_id = _create_template(workflow_db, "admin_cancel")
    instance = _start_instance(workflow_db, tpl_id, 108)
    inst_id = instance["id"]

    resp = workflow_db.post(f"/api/v1/workflows/instances/{inst_id}/cancel")
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "cancelled"

    resp = workflow_db.get(f"/api/v1/workflows/instances/{inst_id}")
    assert resp.json()["status"] == "cancelled"
