"""Integration tests for tenders router."""

import pytest


@pytest.fixture(scope="module")
def tender_db(client_with_project_db):
    return client_with_project_db


def _tender_payload(name: str, stage: str = "new"):
    return {
        "name": name,
        "customer_name": "Test Customer",
        "project_type": "KM",
        "volume": 100.0,
        "volume_unit": "m2",
        "complexity": "medium",
        "nmc": 100000.0,
        "our_price": 120000.0,
        "stage": stage,
        "region": "Moscow",
    }


def test_list_tenders_empty(tender_db):
    resp = tender_db.get("/api/v1/tenders")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["items"] == []


def test_next_kp_number(tender_db):
    resp = tender_db.get("/api/v1/tenders/next-kp-number")
    assert resp.status_code == 200, resp.text
    assert "kp_number" in resp.json()


def test_create_tender(tender_db):
    resp = tender_db.post("/api/v1/tenders", json=_tender_payload("Create tender"))
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["name"] == "Create tender"
    assert data["status"] == "draft"


def test_get_tender(tender_db):
    create_resp = tender_db.post("/api/v1/tenders", json=_tender_payload("Get tender"))
    tender_id = create_resp.json()["id"]
    resp = tender_db.get(f"/api/v1/tenders/{tender_id}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["name"] == "Get tender"


def test_update_tender(tender_db):
    create_resp = tender_db.post(
        "/api/v1/tenders", json=_tender_payload("Update tender")
    )
    tender_id = create_resp.json()["id"]
    resp = tender_db.patch(
        f"/api/v1/tenders/{tender_id}", json={"name": "Updated tender"}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["name"] == "Updated tender"


def test_update_stage_creates_project(tender_db):
    create_resp = tender_db.post(
        "/api/v1/tenders", json=_tender_payload("Winning tender")
    )
    tender_id = create_resp.json()["id"]
    resp = tender_db.patch(f"/api/v1/tenders/{tender_id}/stage", json={"stage": "won"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["stage"] == "won"
    assert data["project_created"] is not None


def test_portfolio_summary(tender_db):
    tender_db.post(
        "/api/v1/tenders", json=_tender_payload("Active tender", stage="new")
    )
    resp = tender_db.get("/api/v1/tenders/portfolio-summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "active_count" in data
    assert "pipeline" in data


def test_import_tenders(tender_db):
    resp = tender_db.post(
        "/api/v1/tenders/import",
        json=[
            {"name": "Imported A", "customer_name": "Customer A"},
            {"name": "", "customer_name": "Customer B"},
        ],
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["created"] == 1
    assert data["skipped"] == 1


def test_calculate_tender(tender_db):
    create_resp = tender_db.post("/api/v1/tenders", json=_tender_payload("Calc tender"))
    tender_id = create_resp.json()["id"]
    resp = tender_db.post(f"/api/v1/tenders/{tender_id}/calculate")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "total_hours" in data
    assert "team_size" in data


def test_generate_preview(tender_db):
    create_resp = tender_db.post(
        "/api/v1/tenders", json=_tender_payload("Preview tender")
    )
    tender_id = create_resp.json()["id"]
    resp = tender_db.post(
        f"/api/v1/tenders/{tender_id}/generate-preview",
        json={"doc_type": "offer", "name": "Preview", "format": "pdf"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["name"] == "Preview"


def test_tender_tasks(tender_db):
    create_resp = tender_db.post(
        "/api/v1/tenders", json=_tender_payload("Tasks tender")
    )
    tender_id = create_resp.json()["id"]
    resp = tender_db.get(f"/api/v1/tenders/{tender_id}/tasks")
    assert resp.status_code == 200, resp.text
    assert resp.json() == []


def test_export_tenders(tender_db):
    tender_db.post("/api/v1/tenders", json=_tender_payload("Export tender"))
    resp = tender_db.get("/api/v1/tenders/export")
    assert resp.status_code == 200, resp.text
    assert (
        resp.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
