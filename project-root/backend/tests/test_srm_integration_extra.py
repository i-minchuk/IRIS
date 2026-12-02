"""Extra integration tests for SRM router filters and attachments."""

import io

import pytest


def _supplier_payload(name):
    return {
        "name": name,
        "inn": "1234567890",
        "type": "manufacturer",
        "category": "materials",
        "contact_name": "Ivan",
        "contact_email": "ivan@example.com",
        "contact_phone": "+79000000000",
        "address": "Moscow",
    }


@pytest.mark.asyncio
async def test_srm_contract_attachment(client_with_admin_db):
    with client_with_admin_db as client:
        content = b"%PDF-1.4 contract"
        resp = client.post(
            "/api/v1/srm/contracts/attachments",
            files={"file": ("contract.pdf", io.BytesIO(content), "application/pdf")},
        )
        assert resp.status_code in (200, 201), resp.text
        stored_name = resp.json()["stored_name"]

        resp = client.get(f"/api/v1/srm/contracts/attachments/{stored_name}")
        assert resp.status_code == 200
        assert resp.content == content


@pytest.mark.asyncio
async def test_srm_filters(client_with_admin_db):
    with client_with_admin_db as client:
        resp = client.post(
            "/api/v1/srm/suppliers", json=_supplier_payload("Filter Supplier")
        )
        assert resp.status_code == 201, resp.text
        supplier_id = resp.json()["id"]

        resp = client.get("/api/v1/srm/suppliers", params={"category": "materials"})
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

        resp = client.get("/api/v1/srm/suppliers", params={"status": "draft"})
        assert resp.status_code == 200
        assert any(s["id"] == supplier_id for s in resp.json())


@pytest.mark.asyncio
async def test_srm_purchase_request_status_flow(client_with_admin_db):
    with client_with_admin_db as client:
        resp = client.post(
            "/api/v1/srm/purchase-requests",
            json={
                "title": "Flow request",
                "project_id": 1,
                "project_name": "Proj",
                "requester": "user",
                "amount": 1000,
                "priority": "high",
            },
        )
        assert resp.status_code == 201, resp.text
        request_id = resp.json()["id"]

        for status in ["submitted", "approved"]:
            resp = client.patch(
                f"/api/v1/srm/purchase-requests/{request_id}",
                json={"status": status},
            )
            assert resp.status_code == 200, resp.text
            assert resp.json()["status"] == status

        resp = client.get(
            "/api/v1/srm/purchase-requests", params={"status": "approved"}
        )
        assert resp.status_code == 200
        assert any(r["id"] == request_id for r in resp.json())
