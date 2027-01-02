"""Integration tests for SRM (procurement) router."""

import pytest


@pytest.fixture(scope="module")
def srm_db(client_with_project_db):
    return client_with_project_db


def _supplier_payload(name: str) -> dict:
    return {
        "name": name,
        "inn": "7707083893",
        "kpp": "773601001",
        "ogrn": "1027700132195",
        "type": "manufacturer",
        "category": "materials",
        "status": "draft",
        "rating": 4.5,
        "contact_name": "Иванов И.И.",
        "contact_email": "ivanov@example.com",
        "contact_phone": "+79990000000",
        "address": "Москва",
        "website": "https://example.com",
    }


def test_supplier_crud(srm_db):
    create_resp = srm_db.post(
        "/api/v1/srm/suppliers", json=_supplier_payload("Supplier A")
    )
    assert create_resp.status_code == 201, create_resp.text
    supplier_id = create_resp.json()["id"]

    list_resp = srm_db.get("/api/v1/srm/suppliers")
    assert list_resp.status_code == 200, list_resp.text
    assert any(s["id"] == supplier_id for s in list_resp.json())

    get_resp = srm_db.get(f"/api/v1/srm/suppliers/{supplier_id}")
    assert get_resp.status_code == 200, get_resp.text

    patch_resp = srm_db.patch(
        f"/api/v1/srm/suppliers/{supplier_id}", json={"status": "active"}
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["status"] == "active"

    del_resp = srm_db.delete(f"/api/v1/srm/suppliers/{supplier_id}")
    assert del_resp.status_code == 204, del_resp.text


def test_customer_crud(srm_db):
    payload = _supplier_payload("Customer A")
    payload["type"] = "customer"
    create_resp = srm_db.post("/api/v1/srm/customers", json=payload)
    assert create_resp.status_code == 201, create_resp.text
    customer_id = create_resp.json()["id"]

    list_resp = srm_db.get("/api/v1/srm/customers")
    assert list_resp.status_code == 200, list_resp.text
    assert any(c["id"] == customer_id for c in list_resp.json())

    patch_resp = srm_db.patch(
        f"/api/v1/srm/customers/{customer_id}", json={"status": "active"}
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["status"] == "active"

    del_resp = srm_db.delete(f"/api/v1/srm/customers/{customer_id}")
    assert del_resp.status_code == 204, del_resp.text


def test_purchase_request_crud(srm_db):
    create_resp = srm_db.post(
        "/api/v1/srm/purchase-requests",
        json={
            "title": "Purchase request A",
            "description": "need materials",
            "project_id": 1,
            "project_name": "Test Project",
            "requester": "user@example.com",
            "amount": 150000.0,
            "currency": "RUB",
            "priority": "high",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    request_id = create_resp.json()["id"]

    list_resp = srm_db.get("/api/v1/srm/purchase-requests")
    assert list_resp.status_code == 200, list_resp.text
    assert any(r["id"] == request_id for r in list_resp.json())

    patch_resp = srm_db.patch(
        f"/api/v1/srm/purchase-requests/{request_id}", json={"status": "submitted"}
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["status"] == "submitted"

    del_resp = srm_db.delete(f"/api/v1/srm/purchase-requests/{request_id}")
    assert del_resp.status_code == 204, del_resp.text


def test_contract_order_invoice_crud(srm_db):
    customer_resp = srm_db.post(
        "/api/v1/srm/customers",
        json={
            **_supplier_payload("Contract customer"),
            "type": "customer",
            "status": "active",
        },
    )
    assert customer_resp.status_code == 201, customer_resp.text
    customer_id = customer_resp.json()["id"]

    contract_resp = srm_db.post(
        "/api/v1/srm/contracts",
        json={
            "number": "C-001",
            "title": "Contract A",
            "supplier_id": customer_id,
            "supplier_name": "Contract customer",
            "status": "draft",
            "amount": 500000.0,
            "currency": "RUB",
            "project_id": 1,
            "project_name": "Test Project",
        },
    )
    assert contract_resp.status_code == 201, contract_resp.text
    contract_id = contract_resp.json()["id"]

    order_resp = srm_db.post(
        "/api/v1/srm/orders",
        json={
            "number": "PO-001",
            "contract_id": contract_id,
            "supplier_name": "Contract customer",
            "status": "draft",
            "amount": 100000.0,
            "currency": "RUB",
            "project_id": 1,
            "project_name": "Test Project",
        },
    )
    assert order_resp.status_code == 201, order_resp.text
    order_id = order_resp.json()["id"]

    invoice_resp = srm_db.post(
        "/api/v1/srm/invoices",
        json={
            "number": "INV-001",
            "supplier_name": "Contract customer",
            "contract_id": contract_id,
            "order_id": order_id,
            "status": "received",
            "amount": 50000.0,
            "currency": "RUB",
        },
    )
    assert invoice_resp.status_code == 201, invoice_resp.text
    invoice_id = invoice_resp.json()["id"]

    get_resp = srm_db.get(f"/api/v1/srm/invoices/{invoice_id}")
    assert get_resp.status_code == 200, get_resp.text

    # Заказ проходит валидную цепочку переходов: draft → submitted → confirmed
    patch_resp = srm_db.patch(
        f"/api/v1/srm/orders/{order_id}", json={"status": "confirmed"}
    )
    assert patch_resp.status_code == 409, patch_resp.text

    patch_resp = srm_db.patch(
        f"/api/v1/srm/orders/{order_id}", json={"status": "submitted"}
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["status"] == "submitted"

    patch_resp = srm_db.patch(
        f"/api/v1/srm/orders/{order_id}", json={"status": "confirmed"}
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["status"] == "confirmed"

    for endpoint in [
        f"/api/v1/srm/invoices/{invoice_id}",
        f"/api/v1/srm/orders/{order_id}",
        f"/api/v1/srm/contracts/{contract_id}",
        f"/api/v1/srm/customers/{customer_id}",
    ]:
        del_resp = srm_db.delete(endpoint)
        assert del_resp.status_code == 204, del_resp.text
