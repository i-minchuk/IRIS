"""Integration tests for SRM router with real SQLite DB and admin user."""
import pytest


@pytest.mark.asyncio
async def test_srm_supplier_crud(client_with_admin_db):
    with client_with_admin_db as client:
        response = client.post(
            "/api/v1/srm/suppliers",
            json={
                "name": "Supplier A",
                "inn": "1234567890",
                "type": "manufacturer",
                "category": "materials",
                "contact_name": "Ivan",
                "contact_email": "ivan@example.com",
                "contact_phone": "+79000000000",
                "address": "Moscow",
            },
        )
        assert response.status_code == 201
        supplier_id = response.json()["id"]

        response = client.get("/api/v1/srm/suppliers")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/srm/suppliers/{supplier_id}")
        assert response.status_code == 200

        response = client.patch(
            f"/api/v1/srm/suppliers/{supplier_id}",
            json={"status": "approved"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "approved"

        response = client.delete(f"/api/v1/srm/suppliers/{supplier_id}")
        assert response.status_code == 204


@pytest.mark.asyncio
async def test_srm_customer_crud(client_with_admin_db):
    with client_with_admin_db as client:
        response = client.post(
            "/api/v1/srm/customers",
            json={
                "name": "Customer A",
                "inn": "1234567890",
                "type": "customer",
                "category": "supply",
                "contact_name": "Petr",
                "contact_email": "petr@example.com",
                "contact_phone": "+79000000001",
                "address": "SPb",
            },
        )
        assert response.status_code == 201
        customer_id = response.json()["id"]

        response = client.get("/api/v1/srm/customers")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/srm/customers/{customer_id}")
        assert response.status_code == 200

        response = client.patch(
            f"/api/v1/srm/customers/{customer_id}",
            json={"status": "active"},
        )
        assert response.status_code == 200

        response = client.delete(f"/api/v1/srm/customers/{customer_id}")
        assert response.status_code == 204


@pytest.mark.asyncio
async def test_srm_purchase_request_crud(client_with_admin_db):
    with client_with_admin_db as client:
        response = client.post(
            "/api/v1/srm/purchase-requests",
            json={
                "title": "Need materials",
                "project_id": 1,
                "project_name": "Proj",
                "requester": "user",
                "amount": 1000,
                "priority": "high",
            },
        )
        assert response.status_code == 201
        request_id = response.json()["id"]

        response = client.get("/api/v1/srm/purchase-requests")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/srm/purchase-requests/{request_id}")
        assert response.status_code == 200

        response = client.patch(
            f"/api/v1/srm/purchase-requests/{request_id}",
            json={"status": "submitted"},
        )
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_srm_contract_order_invoice(client_with_admin_db):
    with client_with_admin_db as client:
        # supplier
        response = client.post(
            "/api/v1/srm/suppliers",
            json={
                "name": "Supplier B",
                "inn": "0987654321",
                "type": "distributor",
                "category": "equipment",
                "contact_name": "Sidor",
                "contact_email": "sidor@example.com",
                "contact_phone": "+79000000002",
                "address": "Kazan",
            },
        )
        assert response.status_code == 201
        supplier_id = response.json()["id"]

        # contract
        response = client.post(
            "/api/v1/srm/contracts",
            json={
                "number": "C-001",
                "title": "Contract 1",
                "supplier_id": supplier_id,
                "supplier_name": "Supplier B",
                "amount": 5000,
                "project_id": 1,
                "project_name": "Proj",
            },
        )
        assert response.status_code == 201
        contract_id = response.json()["id"]

        # order
        response = client.post(
            "/api/v1/srm/orders",
            json={
                "number": "O-001",
                "contract_id": contract_id,
                "supplier_name": "Supplier B",
                "amount": 3000,
                "project_id": 1,
                "project_name": "Proj",
            },
        )
        assert response.status_code == 201
        order_id = response.json()["id"]

        # invoice
        response = client.post(
            "/api/v1/srm/invoices",
            json={
                "number": "I-001",
                "supplier_name": "Supplier B",
                "contract_id": contract_id,
                "order_id": order_id,
                "amount": 3000,
            },
        )
        assert response.status_code == 201
        invoice_id = response.json()["id"]

        response = client.get("/api/v1/srm/contracts")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get("/api/v1/srm/orders")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get("/api/v1/srm/invoices")
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.patch(
            f"/api/v1/srm/invoices/{invoice_id}",
            json={"status": "paid"},
        )
        assert response.status_code == 200
