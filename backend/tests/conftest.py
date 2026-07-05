"""Test fixtures — isolated in-memory DB per test session."""
import asyncio
import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["ENVIRONMENT"] = "development"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest_asyncio.fixture
async def client():
    from app.core.security import hash_password
    from app.database import SessionLocal, init_db
    from app.repositories import UserRepository
    from app.services.capability_registry import registry
    from app.tools import load_builtin_tools

    await init_db()
    registry.load()
    load_builtin_tools()
    async with SessionLocal() as db:
        users = UserRepository(db)
        if await users.get_by_username("admin") is None:
            await users.create(username="admin", email="admin@test.local",
                               password_hash=hash_password("AdminPass123"), role="admin")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_headers(client):
    resp = await client.post("/api/auth/login",
                             json={"username": "admin", "password": "AdminPass123"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
