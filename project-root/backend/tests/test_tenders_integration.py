"""Integration tests for tenders router with real SQLite DB."""

import io

import pytest


def _create_tender(client, name="Test Tender"):
    resp = client.post(
        "/api/v1/tenders",
        json={
            "name": name,
            "customer_name": "Customer A",
            "project_type": "KM",
            "volume": 100,
            "volume_unit": "m2",
            "complexity": "medium",
            "nmc": 100000,
            "our_price": 120000,
            "stage": "new",
        },
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"], resp.json()["kp_number"]


@pytest.mark.asyncio
async def test_tender_crud_and_filters(client_with_admin_db):
    with client_with_admin_db as client:
        tender_id, _ = _create_tender(client)

        resp = client.get("/api/v1/tenders")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1

        resp = client.get(f"/api/v1/tenders/{tender_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == tender_id

        resp = client.patch(
            f"/api/v1/tenders/{tender_id}",
            json={"name": "Updated Tender"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Tender"

        resp = client.get("/api/v1/tenders", params={"stage": "new"})
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1


@pytest.mark.asyncio
async def test_tender_portfolio_summary_and_export(client_with_admin_db):
    with client_with_admin_db as client:
        _create_tender(client)

        resp = client.get("/api/v1/tenders/portfolio-summary")
        assert resp.status_code == 200
        assert "pipeline" in resp.json()

        resp = client.get("/api/v1/tenders/export")
        assert resp.status_code == 200
        assert (
            resp.headers["content-type"]
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

        resp = client.get("/api/v1/tenders/next-kp-number")
        assert resp.status_code == 200
        assert "kp_number" in resp.json()


@pytest.mark.asyncio
async def test_tender_calculate_and_stage_to_won(client_with_admin_db):
    with client_with_admin_db as client:
        tender_id, _ = _create_tender(client)

        resp = client.post(f"/api/v1/tenders/{tender_id}/calculate")
        assert resp.status_code == 200, resp.text
        assert resp.json()["total_hours"] > 0

        resp = client.patch(
            f"/api/v1/tenders/{tender_id}/stage",
            json={"stage": "won"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["stage"] == "won"
        assert resp.json()["project_created"] is not None

        resp = client.get(f"/api/v1/tenders/{tender_id}")
        assert resp.json()["stage"] == "won"


@pytest.mark.asyncio
async def test_tender_import_and_create_project(client_with_admin_db):
    with client_with_admin_db as client:
        tender_id, _ = _create_tender(client)

        resp = client.post(
            "/api/v1/tenders/import",
            json=[
                {
                    "name": "Imported Tender",
                    "customer_name": "Customer B",
                    "stage": "new",
                }
            ],
        )
        assert resp.status_code == 201, resp.text
        assert resp.json()["created"] == 1

        resp = client.post(f"/api/v1/tenders/{tender_id}/create-project")
        assert resp.status_code in (200, 201), resp.text
        assert resp.json()["name"]


@pytest.mark.asyncio
async def test_tender_standard_attachments(client_with_admin_db):
    with client_with_admin_db as client:
        content = b"%PDF-1.4 test"
        resp = client.post(
            "/api/v1/tenders/standard-attachments",
            files={"file": ("test.pdf", io.BytesIO(content), "application/pdf")},
        )
        assert resp.status_code == 200, resp.text
        stored_name = resp.json()["stored_name"]

        resp = client.get(f"/api/v1/tenders/standard-attachments/{stored_name}")
        assert resp.status_code == 200
        assert resp.content == content
