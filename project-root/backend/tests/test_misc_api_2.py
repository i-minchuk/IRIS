"""Integration tests for calendar, monitoring, notifications, production, references."""

import pytest


@pytest.fixture(scope="module")
def misc2_db(client_with_project_db):
    return client_with_project_db


# ---------- Calendar ----------


def test_calendar_events(misc2_db):
    resp = misc2_db.get("/api/v1/calendar/events")
    assert resp.status_code == 200, resp.text
    assert isinstance(resp.json(), list)


def test_calendar_birthdays(misc2_db):
    resp = misc2_db.get("/api/v1/calendar/birthdays")
    assert resp.status_code == 200, resp.text
    assert isinstance(resp.json(), list)


# ---------- Monitoring ----------


def test_monitoring_health_and_metrics(misc2_db):
    resp = misc2_db.get("/monitoring/health")
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "ok"

    resp = misc2_db.get("/monitoring/health/db")
    assert resp.status_code == 200, resp.text

    resp = misc2_db.get("/monitoring/health/qdrant")
    assert resp.status_code == 200, resp.text

    resp = misc2_db.get("/monitoring/metrics")
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"].startswith("text/plain")


# ---------- Notifications ----------


def test_notifications_crud(misc2_db):
    resp = misc2_db.get("/api/v1/notifications")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "items" in data

    resp = misc2_db.patch("/api/v1/notifications/read-all")
    assert resp.status_code == 200, resp.text

    resp = misc2_db.patch("/api/v1/notifications/999/read")
    assert resp.status_code == 404, resp.text

    resp = misc2_db.delete("/api/v1/notifications/999")
    assert resp.status_code == 404, resp.text


# ---------- Production ----------


def test_production_strategy(misc2_db):
    resp = misc2_db.get("/api/v1/production/strategy")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "departments" in data


def test_production_seed_and_crud(misc2_db):
    resp = misc2_db.post("/api/v1/production/strategy/seed")
    assert resp.status_code == 200, resp.text

    dept_resp = misc2_db.post(
        "/api/v1/production/departments",
        json={
            "key": "test-dept",
            "label": "Test Dept",
            "shortLabel": "TDept",
            "color": "#000",
            "bg": "#fff",
            "border": "#ccc",
            "position": 100,
        },
    )
    assert dept_resp.status_code == 201, dept_resp.text

    patch_resp = misc2_db.patch(
        "/api/v1/production/departments/test-dept",
        json={"label": "Updated Dept"},
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["label"] == "Updated Dept"

    del_resp = misc2_db.delete("/api/v1/production/departments/test-dept")
    assert del_resp.status_code == 204, del_resp.text


# ---------- References ----------


def test_glossary_crud(misc2_db):
    create_resp = misc2_db.post(
        "/api/v1/references/glossary",
        json={
            "term": "MTO",
            "definition": "Material and technical supply",
            "department": "Снабжение",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    term_id = create_resp.json()["id"]

    list_resp = misc2_db.get("/api/v1/references/glossary")
    assert list_resp.status_code == 200, list_resp.text
    assert any(t["id"] == term_id for t in list_resp.json())

    del_resp = misc2_db.delete(f"/api/v1/references/glossary/{term_id}")
    assert del_resp.status_code == 204, del_resp.text


def test_standards_crud(misc2_db):
    create_resp = misc2_db.post(
        "/api/v1/references/standards",
        json={
            "name": "ГОСТ Р 21.101-2020",
            "code": "ГОСТ Р 21.101-2020",
            "description": "СПДС",
            "requirements": [],
            "source": "manual",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    std_id = create_resp.json()["id"]

    list_resp = misc2_db.get("/api/v1/references/standards")
    assert list_resp.status_code == 200, list_resp.text
    assert any(s["id"] == std_id for s in list_resp.json())

    del_resp = misc2_db.delete(f"/api/v1/references/standards/{std_id}")
    assert del_resp.status_code == 204, del_resp.text
