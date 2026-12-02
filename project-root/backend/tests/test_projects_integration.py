"""Integration tests for projects router with real SQLite DB."""

import pytest


def _create_project(client, name, code):
    resp = client.post(
        "/api/v1/projects",
        json={
            "name": name,
            "code": code,
            "status": "active",
            "stage": "design",
        },
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_project_lifecycle(client_with_admin_db):
    with client_with_admin_db as client:
        project_id = _create_project(client, "Lifecycle Project", "LP-001")

        resp = client.get("/api/v1/projects")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1

        resp = client.patch(
            f"/api/v1/projects/{project_id}",
            json={"name": "Updated Project"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Project"

        resp = client.get(f"/api/v1/projects/{project_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == project_id

        resp = client.post(
            f"/api/v1/projects/{project_id}/archive", json={"reason": "done"}
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "archived"

        resp = client.post(f"/api/v1/projects/{project_id}/unarchive")
        assert resp.status_code == 200
        assert resp.json()["status"] == "active"


@pytest.mark.asyncio
async def test_project_tree_and_structure(client_with_admin_db):
    with client_with_admin_db as client:
        project_id = _create_project(client, "Tree Project", "TP-001")

        resp = client.post(
            f"/api/v1/projects/{project_id}/stages",
            json={"name": "Stage 1", "code": "S1", "sort_order": 1},
        )
        assert resp.status_code in (200, 201), resp.text
        stage_id = resp.json()["id"]

        resp = client.post(
            f"/api/v1/projects/stages/{stage_id}/kits",
            json={"name": "Kit 1", "code": "K1", "sort_order": 1},
        )
        assert resp.status_code in (200, 201), resp.text
        kit_id = resp.json()["id"]

        resp = client.post(
            f"/api/v1/projects/kits/{kit_id}/sections",
            json={"name": "Section 1", "code": "SEC1", "sort_order": 1},
        )
        assert resp.status_code in (200, 201), resp.text

        resp = client.get(f"/api/v1/projects/{project_id}/tree")
        assert resp.status_code == 200
        assert resp.json()["stages"]


@pytest.mark.asyncio
async def test_project_delete_without_documents(client_with_admin_db):
    with client_with_admin_db as client:
        project_id = _create_project(client, "Delete Project", "DP-001")

        resp = client.delete(f"/api/v1/projects/{project_id}")
        assert resp.status_code == 200
        assert resp.json()["deleted"] is True

        resp = client.get(f"/api/v1/projects/{project_id}")
        assert resp.status_code == 404
