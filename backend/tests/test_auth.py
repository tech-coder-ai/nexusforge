"""Authentication flow tests."""
import pytest


@pytest.mark.asyncio
async def test_login_success(client):
    resp = await client.post("/api/auth/login",
                             json={"username": "admin", "password": "AdminPass123"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"] and body["refresh_token"]


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    resp = await client.post("/api/auth/login",
                             json={"username": "admin", "password": "wrong"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_refresh_rotation(client):
    login = await client.post("/api/auth/login",
                              json={"username": "admin", "password": "AdminPass123"})
    refresh_token = login.json()["refresh_token"]

    r1 = await client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert r1.status_code == 200

    # Old refresh token must now be rejected (rotation)
    r2 = await client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert r2.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_auth(client):
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me(client, auth_headers):
    resp = await client.get("/api/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["username"] == "admin"
