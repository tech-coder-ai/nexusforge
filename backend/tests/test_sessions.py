"""Session CRUD + export tests."""
import pytest


@pytest.mark.asyncio
async def test_session_crud(client, auth_headers):
    created = await client.post("/api/sessions", headers=auth_headers,
                                json={"title": "Test session", "tags": ["test"]})
    assert created.status_code == 201
    sid = created.json()["id"]

    listed = await client.get("/api/sessions", headers=auth_headers)
    assert listed.status_code == 200
    assert any(s["id"] == sid for s in listed.json()["items"])

    updated = await client.put(f"/api/sessions/{sid}", headers=auth_headers,
                               json={"status": "archived"})
    assert updated.json()["status"] == "archived"

    exported = await client.get(f"/api/sessions/{sid}/export?format=markdown",
                                headers=auth_headers)
    assert exported.status_code == 200
    assert "Test session" in exported.text

    deleted = await client.delete(f"/api/sessions/{sid}", headers=auth_headers)
    assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_session_not_found(client, auth_headers):
    resp = await client.get("/api/sessions/nonexistent", headers=auth_headers)
    assert resp.status_code == 404
