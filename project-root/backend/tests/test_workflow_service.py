"""Integration tests for workflow service via API."""

import pytest


@pytest.fixture(scope="module")
def workflow_db(client_with_project_db):
    """Re-use the project-scoped TestClient for workflow tests."""
    return client_with_project_db


@pytest.fixture(scope="module")
def admin_headers(workflow_db):
    """Headers are not required for the mocked auth client, but keep API uniform."""
    return {}


def _tpl_payload(code: str):
    return {
        "name": f"Test {code}",
        "code": code,
        "description": "test template",
        "steps_schema": [
            {
                "id": "step_1",
                "name": "First step",
                "role": "engineer",
                "assignment_type": "any_of",
                "approval_type": "approve",
                "deadline_hours": 24,
                "auto_transition": {"on_approve": "next"},
            },
            {
                "id": "step_2",
                "name": "Final step",
                "role": "admin",
                "assignment_type": "any_of",
                "approval_type": "approve",
                "deadline_hours": 24,
                "auto_transition": {"on_approve": "complete"},
            },
        ],
        "is_default": False,
    }


def test_create_template(workflow_db):
    resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_create")
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["code"] == "test_create"
    assert data["steps_schema"][0]["name"] == "First step"


def test_list_templates_and_predefined_seed(workflow_db):
    resp = workflow_db.get("/api/v1/workflows/templates")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["total"] >= 1


def test_get_template(workflow_db):
    create_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_get")
    )
    tpl_id = create_resp.json()["id"]
    resp = workflow_db.get(f"/api/v1/workflows/templates/{tpl_id}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["code"] == "test_get"


def test_update_template(workflow_db):
    create_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_upd")
    )
    tpl_id = create_resp.json()["id"]
    resp = workflow_db.patch(
        f"/api/v1/workflows/templates/{tpl_id}", json={"name": "Updated name"}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["name"] == "Updated name"


def test_delete_template(workflow_db):
    create_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_del")
    )
    tpl_id = create_resp.json()["id"]
    resp = workflow_db.delete(f"/api/v1/workflows/templates/{tpl_id}")
    assert resp.status_code == 204, resp.text


def test_start_workflow_instance(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_start")
    )
    tpl_id = tpl_resp.json()["id"]
    resp = workflow_db.post(
        "/api/v1/workflows/start",
        json={
            "template_id": tpl_id,
            "document_id": 1,
            "document_name": "Test doc",
            "project_id": 1,
            "launch_comment": "go",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["status"] == "running"
    assert len(data["steps"]) == 2
    assert data["steps"][0]["status"] == "in_progress"


def test_list_and_get_instances(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_list")
    )
    tpl_id = tpl_resp.json()["id"]
    start_resp = workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 2, "document_name": "Doc 2"},
    )
    inst_id = start_resp.json()["id"]
    list_resp = workflow_db.get("/api/v1/workflows/instances")
    assert list_resp.status_code == 200, list_resp.text
    assert any(i["id"] == inst_id for i in list_resp.json()["instances"])

    get_resp = workflow_db.get(f"/api/v1/workflows/instances/{inst_id}")
    assert get_resp.status_code == 200, get_resp.text
    assert get_resp.json()["id"] == inst_id


def test_approve_step_completes_workflow(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_approve")
    )
    tpl_id = tpl_resp.json()["id"]
    start_resp = workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 3, "document_name": "Doc 3"},
    )
    inst = start_resp.json()
    step_id = inst["steps"][0]["id"]
    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/approve", json={"comment": "ok"}
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "approved"


def test_reject_step_returns_to_author(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_reject")
    )
    tpl_id = tpl_resp.json()["id"]
    start_resp = workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 4, "document_name": "Doc 4"},
    )
    step_id = start_resp.json()["steps"][0]["id"]
    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/reject",
        json={"reason": "needs rework", "return_to_author": True},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "rejected"


def test_delegate_step(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_delegate")
    )
    tpl_id = tpl_resp.json()["id"]
    start_resp = workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 5, "document_name": "Doc 5"},
    )
    step_id = start_resp.json()["steps"][0]["id"]
    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/delegate",
        json={"delegate_to": 1, "reason": "vacation"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["delegate_to"] == 1


def test_cancel_instance(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_cancel")
    )
    tpl_id = tpl_resp.json()["id"]
    start_resp = workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 6, "document_name": "Doc 6"},
    )
    inst_id = start_resp.json()["id"]
    resp = workflow_db.post(f"/api/v1/workflows/instances/{inst_id}/cancel")
    assert resp.status_code == 200, resp.text
    inst_resp = workflow_db.get(f"/api/v1/workflows/instances/{inst_id}")
    assert inst_resp.json()["status"] == "cancelled"


def test_workflow_comments_and_audit(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_cmt")
    )
    tpl_id = tpl_resp.json()["id"]
    start_resp = workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 7, "document_name": "Doc 7"},
    )
    step_id = start_resp.json()["steps"][0]["id"]
    inst_id = start_resp.json()["id"]

    cmt_resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/comments", json={"text": "please review"}
    )
    assert cmt_resp.status_code == 201, cmt_resp.text

    list_resp = workflow_db.get(f"/api/v1/workflows/steps/{step_id}/comments")
    assert list_resp.status_code == 200, list_resp.text
    assert len(list_resp.json()) >= 1

    audit_resp = workflow_db.get(f"/api/v1/workflows/audit/{inst_id}")
    assert audit_resp.status_code == 200, audit_resp.text
    assert any(e["action"] == "started" for e in audit_resp.json()["logs"])


def test_routing_rules_and_match(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_rule")
    )
    tpl_id = tpl_resp.json()["id"]
    rule_resp = workflow_db.post(
        "/api/v1/workflows/routing-rules",
        json={
            "name": "Rule for project 1",
            "project_id": 1,
            "template_id": tpl_id,
            "priority": 10,
        },
    )
    assert rule_resp.status_code == 201, rule_resp.text
    rule_id = rule_resp.json()["id"]

    list_resp = workflow_db.get("/api/v1/workflows/routing-rules")
    assert list_resp.status_code == 200, list_resp.text
    assert any(r["id"] == rule_id for r in list_resp.json())

    match_resp = workflow_db.get("/api/v1/workflows/routing-rules/match?project_id=1")
    assert match_resp.status_code == 200, match_resp.text
    assert match_resp.json()["matched"] is True


def test_my_tasks_and_deadline_overview(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_tasks")
    )
    tpl_id = tpl_resp.json()["id"]
    workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 8, "document_name": "Doc 8"},
    )

    tasks_resp = workflow_db.get("/api/v1/workflows/my-tasks")
    assert tasks_resp.status_code == 200, tasks_resp.text
    assert len(tasks_resp.json()["tasks"]) >= 1

    overview_resp = workflow_db.get("/api/v1/workflows/deadline-overview")
    assert overview_resp.status_code == 200, overview_resp.text
    assert overview_resp.json()["total"] >= 1


def test_check_overdue_and_deadline_soon(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_overdue")
    )
    tpl_id = tpl_resp.json()["id"]
    workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 9, "document_name": "Doc 9"},
    )

    resp = workflow_db.post("/api/v1/workflows/escalation/run")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "checked" in data
    assert "escalated" in data
    assert "reminded" in data


def test_sign_and_approve_step(workflow_db):
    tpl_resp = workflow_db.post(
        "/api/v1/workflows/templates", json=_tpl_payload("test_sign")
    )
    tpl_id = tpl_resp.json()["id"]
    start_resp = workflow_db.post(
        "/api/v1/workflows/start",
        json={"template_id": tpl_id, "document_id": 10, "document_name": "Doc 10"},
    )
    step_id = start_resp.json()["steps"][0]["id"]
    resp = workflow_db.post(
        f"/api/v1/workflows/steps/{step_id}/sign",
        json={"comment": "signed", "ip_address": "127.0.0.1"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "signed_and_approved"
    assert resp.json()["signature_hash"]
