"""Integration tests for reports router."""

import pytest


@pytest.fixture(scope="module")
def reports_db(client_with_project_db):
    return client_with_project_db


def test_generate_projects_report(reports_db):
    resp = reports_db.post(
        "/api/v1/reports/generate",
        json={"template": "projects"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["template"] == "projects"
    assert "rows" in data


def test_generate_tenders_report(reports_db):
    resp = reports_db.post(
        "/api/v1/reports/generate",
        json={"template": "tenders"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["template"] == "tenders"


def test_generate_load_report(reports_db):
    resp = reports_db.post(
        "/api/v1/reports/generate",
        json={"template": "load"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["template"] == "load"


def test_generate_finances_report(reports_db):
    resp = reports_db.post(
        "/api/v1/reports/generate",
        json={"template": "finances"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["template"] == "finances"


def test_generate_documents_report(reports_db):
    resp = reports_db.post(
        "/api/v1/reports/generate",
        json={"template": "documents"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["template"] == "documents"


def test_generate_remarks_report(reports_db):
    resp = reports_db.post(
        "/api/v1/reports/generate",
        json={"template": "remarks"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["template"] == "remarks"


def test_export_report_xlsx(reports_db):
    resp = reports_db.post(
        "/api/v1/reports/export?format=xlsx",
        json={"template": "projects"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


def test_export_report_pdf(reports_db):
    resp = reports_db.post(
        "/api/v1/reports/export?format=pdf",
        json={"template": "projects"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"


def test_download_report_file_validation(reports_db):
    resp = reports_db.get("/api/v1/reports/files/missing.txt")
    assert resp.status_code == 400, resp.text

    resp = reports_db.get("/api/v1/reports/files/report.xlsx")
    assert resp.status_code == 404, resp.text
