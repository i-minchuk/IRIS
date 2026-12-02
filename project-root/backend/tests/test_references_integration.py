"""Integration tests for references router with real SQLite DB."""

import pytest


def _create_document(client, name, number, standard_ids=None):
    payload = {
        "name": name,
        "number": number,
        "project_id": 1,
        "doc_type": "specification",
    }
    if standard_ids:
        payload["standard_ids"] = standard_ids
    resp = client.post("/api/v1/documents", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_glossary_crud(client_with_admin_db):
    with client_with_admin_db as client:
        resp = client.post(
            "/api/v1/references/glossary",
            json={
                "term": "MVP",
                "definition": "Minimum viable product",
                "department": "Process",
            },
        )
        assert resp.status_code == 201, resp.text
        term_id = resp.json()["id"]

        resp = client.get("/api/v1/references/glossary")
        assert resp.status_code == 200
        assert any(t["id"] == term_id for t in resp.json())

        resp = client.get("/api/v1/references/glossary", params={"search": "MVP"})
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

        resp = client.delete(f"/api/v1/references/glossary/{term_id}")
        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_standards_manual_and_by_document(client_with_admin_db):
    with client_with_admin_db as client:
        resp = client.post(
            "/api/v1/references/standards",
            json={
                "name": "GOST 1-1",
                "code": "GOST 1",
                "description": "Base standard",
                "requirements": [
                    {
                        "type": "dimension",
                        "value": "value",
                        "description": "desc",
                        "section": "1",
                    }
                ],
            },
        )
        assert resp.status_code == 201, resp.text
        standard_id = resp.json()["id"]

        resp = client.get("/api/v1/references/standards")
        assert resp.status_code == 200
        assert any(s["id"] == standard_id for s in resp.json())

        doc_id = _create_document(client, "Doc with standard", "DS-001", [standard_id])

        resp = client.get(f"/api/v1/references/standards/by-document/{doc_id}")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

        resp = client.delete(f"/api/v1/references/standards/{standard_id}")
        assert resp.status_code == 204
