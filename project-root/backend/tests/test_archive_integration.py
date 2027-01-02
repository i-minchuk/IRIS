"""Integration tests for Archive router with real SQLite DB."""
from uuid import uuid4

import pytest


@pytest.mark.asyncio
async def test_archive_entry_crud(client_with_project_db):
    with client_with_project_db as client:
        response = client.post(
            "/api/v1/archive/entries",
            json={
                "project_id": 1,
                "entry_type": "document",
                "source_table": "documents",
                "source_id": str(uuid4()),
                "title": "Archive entry",
                "description": "Test",
                "tags": ["tag1"],
            },
        )
        assert response.status_code == 200
        entry_id = response.json()["id"]

        response = client.get("/api/v1/archive/entries", params={"project_id": 1})
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/archive/entries/{entry_id}")
        assert response.status_code == 200

        response = client.put(
            f"/api/v1/archive/entries/{entry_id}",
            json={"title": "Updated entry", "is_pinned": True},
        )
        assert response.status_code == 200
        assert response.json()["title"] == "Updated entry"
        assert response.json()["is_pinned"] is True

        response = client.post(f"/api/v1/archive/entries/{entry_id}/pin")
        assert response.status_code == 200

        response = client.delete(f"/api/v1/archive/entries/{entry_id}/pin")
        assert response.status_code == 200

        response = client.delete(f"/api/v1/archive/entries/{entry_id}")
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_archive_material_and_construction(client_with_project_db):
    with client_with_project_db as client:
        response = client.post(
            "/api/v1/archive/materials",
            json={
                "project_id": 1,
                "material_type": "steel",
                "name": "Steel beam",
                "specification": "100x100",
                "manufacturer": "Plant",
                "quantity": "10.5",
                "unit": "t",
            },
        )
        assert response.status_code == 200
        material_id = response.json()["id"]

        response = client.get("/api/v1/archive/materials", params={"project_id": 1})
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/archive/materials/{material_id}")
        assert response.status_code == 200

        response = client.put(
            f"/api/v1/archive/materials/{material_id}",
            json={"name": "Updated beam"},
        )
        assert response.status_code == 200

        response = client.post(
            "/api/v1/archive/constructions",
            json={
                "project_id": 1,
                "construction_type": "beam",
                "name": "Beam 1",
                "status": "planned",
            },
        )
        assert response.status_code == 200
        construction_id = response.json()["id"]

        response = client.get("/api/v1/archive/constructions", params={"project_id": 1})
        assert response.status_code == 200
        assert len(response.json()) == 1

        response = client.get(f"/api/v1/archive/constructions/{construction_id}")
        assert response.status_code == 200

        response = client.put(
            f"/api/v1/archive/constructions/{construction_id}",
            json={"status": "installed"},
        )
        assert response.status_code == 200

        response = client.get("/api/v1/archive/search", params={"q": "Beam", "project_id": 1})
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_archive_statistics(client_with_project_db):
    with client_with_project_db as client:
        response = client.get("/api/v1/archive/statistics", params={"project_id": 1})
        assert response.status_code == 200

        response = client.get("/api/v1/archive/timeline", params={"project_id": 1})
        assert response.status_code == 200

        response = client.get("/api/v1/archive/search/suggestions", params={"q": "te"})
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_archive_years_and_year_summary(client_with_project_db):
    from datetime import datetime, timezone

    year = datetime.now(timezone.utc).year
    with client_with_project_db as client:
        response = client.get("/api/v1/archive/years")
        assert response.status_code == 200, response.text
        years = response.json()
        assert any(y["year"] == year and y["projects_count"] >= 1 for y in years)

        response = client.get(f"/api/v1/archive/year/{year}")
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["year"] == year
        assert any(p["id"] == 1 for p in data["projects"])
        assert data["summary"]["projects_count"] == len(data["projects"])

        # Год без проектов — пустая сводка, без ошибок
        response = client.get("/api/v1/archive/year/1999")
        assert response.status_code == 200, response.text
        empty = response.json()
        assert empty["projects"] == []
        assert empty["summary"]["projects_count"] == 0


@pytest.mark.asyncio
async def test_archive_export_excel_and_pdf(client_with_project_db):
    with client_with_project_db as client:
        response = client.get(
            "/api/v1/archive/export", params={"project_id": 1, "format": "excel"}
        )
        assert response.status_code == 200, response.text
        assert "spreadsheetml" in response.headers["content-type"]
        assert len(response.content) > 0

        response = client.get(
            "/api/v1/archive/export", params={"project_id": 1, "format": "pdf"}
        )
        assert response.status_code == 501
