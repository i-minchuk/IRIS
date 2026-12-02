"""Integration tests for smaller CRUD modules."""

import pytest


@pytest.fixture(scope="module")
def misc_db(client_with_project_db):
    return client_with_project_db


# ---------- Variables ----------


def test_variable_crud_and_substitute(misc_db):
    create_resp = misc_db.post(
        "/api/v1/variables",
        json={
            "scope": "project",
            "project_id": 1,
            "key": "PROJECT_NAME",
            "value": "Alpha",
            "default_value": "Default",
            "description": "project name variable",
            "is_computed": False,
        },
    )
    assert create_resp.status_code == 200, create_resp.text
    var_id = create_resp.json()["id"]

    list_resp = misc_db.get("/api/v1/variables?project_id=1")
    assert list_resp.status_code == 200, list_resp.text
    assert any(v["id"] == var_id for v in list_resp.json()["items"])

    update_resp = misc_db.patch(
        f"/api/v1/variables/{var_id}", json={"value": "Beta", "reason": "renamed"}
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["value"] == "Beta"

    sub_resp = misc_db.post(
        f"/api/v1/variables/{var_id}/substitute",
        json={"template": "Project: {{PROJECT_NAME}}"},
    )
    assert sub_resp.status_code == 200, sub_resp.text
    assert sub_resp.json()["substituted"] == "Project: Beta"


# ---------- Time tracking ----------


def test_time_session_lifecycle(misc_db):
    start_resp = misc_db.post(
        "/api/v1/time-tracking/sessions/start", json={"project_id": 1}
    )
    assert start_resp.status_code == 200, start_resp.text
    session_id = start_resp.json()["id"]

    list_resp = misc_db.get("/api/v1/time-tracking/sessions")
    assert list_resp.status_code == 200, list_resp.text
    assert any(s["id"] == session_id for s in list_resp.json()["items"])

    stop_resp = misc_db.post(
        f"/api/v1/time-tracking/sessions/{session_id}/stop",
        json={"active_time": 120, "efficiency_score": 85.5},
    )
    assert stop_resp.status_code == 200, stop_resp.text
    assert stop_resp.json()["total_duration"] >= 0

    analytics_resp = misc_db.get("/api/v1/time-tracking/analytics/employee/1")
    assert analytics_resp.status_code == 200, analytics_resp.text
    assert analytics_resp.json()["user_id"] == 1


# ---------- Resources ----------


def test_resources_workload_and_heatmap(misc_db):
    workload_resp = misc_db.get("/api/v1/resources/workload")
    assert workload_resp.status_code == 200, workload_resp.text
    data = workload_resp.json()
    assert "team" in data

    heatmap_resp = misc_db.get("/api/v1/resources/heatmap")
    assert heatmap_resp.status_code == 200, heatmap_resp.text
    assert "departments" in heatmap_resp.json()
