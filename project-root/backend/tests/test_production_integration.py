"""Integration tests for production router with real SQLite DB."""

import pytest


@pytest.mark.asyncio
async def test_production_strategy_seed_and_get(client_with_admin_db):
    with client_with_admin_db as client:
        resp = client.post("/api/v1/production/strategy/seed")
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "departments" in data
        assert "nodes" in data

        resp = client.get("/api/v1/production/strategy")
        assert resp.status_code == 200
        assert resp.json()["departments"]


@pytest.mark.asyncio
async def test_production_department_crud(client_with_admin_db):
    with client_with_admin_db as client:
        resp = client.post(
            "/api/v1/production/departments",
            json={
                "key": "test_dept",
                "label": "Test Department",
                "shortLabel": "TD",
                "color": "#000000",
                "bg": "#FFFFFF",
                "border": "#CCCCCC",
            },
        )
        assert resp.status_code == 201, resp.text

        resp = client.patch(
            "/api/v1/production/departments/test_dept",
            json={"label": "Updated Department"},
        )
        assert resp.status_code == 200
        assert resp.json()["label"] == "Updated Department"

        resp = client.delete("/api/v1/production/departments/test_dept")
        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_production_node_edge_problem(client_with_admin_db):
    with client_with_admin_db as client:
        resp = client.post(
            "/api/v1/production/departments",
            json={
                "key": "node_dept",
                "label": "Node Dept",
                "shortLabel": "ND",
                "color": "#000000",
                "bg": "#FFFFFF",
                "border": "#CCCCCC",
            },
        )
        assert resp.status_code == 201, resp.text

        resp = client.post(
            "/api/v1/production/nodes",
            json={
                "id": "node_1",
                "label": "Node 1",
                "dept": "node_dept",
            },
        )
        assert resp.status_code == 201, resp.text

        resp = client.post(
            "/api/v1/production/edges",
            json={"id": "edge_1", "from": "node_1", "to": "node_1"},
        )
        assert resp.status_code == 201, resp.text

        resp = client.get("/api/v1/production/nodes")
        assert resp.status_code == 200
        assert any(n["id"] == "node_1" for n in resp.json())

        resp = client.post(
            "/api/v1/production/problems",
            json={"id": "problem_1", "title": "Bottleneck"},
        )
        assert resp.status_code == 201, resp.text
        problem_id = resp.json()["id"]

        resp = client.patch(
            f"/api/v1/production/problems/{problem_id}",
            json={"title": "Updated Bottleneck"},
        )
        assert resp.status_code == 200
