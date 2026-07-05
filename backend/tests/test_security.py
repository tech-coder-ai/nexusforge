"""Security controls — password policy, path traversal, API tokens, RBAC."""
import pytest

from app.core.exceptions import ValidationFailedError
from app.core.security import validate_password_policy
from app.tools.filesystem_tool import resolve_in_workspace


def test_password_policy_rejects_weak():
    with pytest.raises(ValidationFailedError):
        validate_password_policy("short")
    with pytest.raises(ValidationFailedError):
        validate_password_policy("alllowercase123")  # no upper


def test_password_policy_accepts_strong():
    validate_password_policy("Str0ngPassword")


def test_path_traversal_blocked(tmp_path):
    with pytest.raises(ValueError):
        resolve_in_workspace("../../etc/passwd", str(tmp_path))
    ok = resolve_in_workspace("src/main.py", str(tmp_path))
    assert str(ok).startswith(str(tmp_path))


@pytest.mark.asyncio
async def test_api_token_lifecycle(client, auth_headers):
    created = await client.post("/api/tokens", headers=auth_headers,
                                json={"name": "ci-token", "expires_in_days": 30})
    assert created.status_code == 201
    body = created.json()
    assert body["token"].startswith("nxf_")

    # Token authenticates
    me = await client.get("/api/auth/me",
                          headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200

    # Revoke → token stops working
    revoked = await client.delete(f"/api/tokens/{body['id']}", headers=auth_headers)
    assert revoked.status_code == 204
    me2 = await client.get("/api/auth/me",
                           headers={"Authorization": f"Bearer {body['token']}"})
    assert me2.status_code == 401


@pytest.mark.asyncio
async def test_health_endpoints(client):
    health = await client.get("/api/health")
    assert health.status_code == 200
    ready = await client.get("/api/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "ok"


@pytest.mark.asyncio
async def test_capability_toggle_filters_agent_tools(client, auth_headers):
    """Disabling a capability must remove its tools from the agent's schema."""
    from app.database import SessionLocal
    from app.models import Session as SessionModel
    from app.services.agent_orchestrator import AgentRun, ApprovalGate

    # Sync capabilities into DB
    resp = await client.get("/api/capabilities", headers=auth_headers)
    assert resp.status_code == 200
    caps = resp.json()
    web = next(c for c in caps if c["id"] == "web-research")
    assert any(t.get("name") == "web_search" for t in web["tools"])

    async def enabled_tool_names():
        async with SessionLocal() as db:
            from sqlalchemy import select
            session = (await db.execute(select(SessionModel).limit(1))).scalars().first()
            if session is None:
                from app.repositories import SessionRepository, UserRepository
                user = await UserRepository(db).get_by_username("admin")
                session = await SessionRepository(db).create(user_id=user.id, title="cap-test")
            run = AgentRun(db, session, send=lambda e: None, gate=ApprovalGate())
            return await run._enabled_tools()

    assert "web_search" in await enabled_tool_names()

    # Disable web-research → its tools disappear
    off = await client.put("/api/capabilities/web-research", headers=auth_headers,
                           json={"is_active": False})
    assert off.status_code == 200
    names = await enabled_tool_names()
    assert "web_search" not in names
    assert "fetch_url" not in names
    assert "read_file" in names  # code-agent still on

    # Re-enable for other tests
    await client.put("/api/capabilities/web-research", headers=auth_headers,
                     json={"is_active": True})


def test_new_tools_registered():
    from app.tools import load_builtin_tools, tool_registry
    load_builtin_tools()
    for name in ("web_search", "http_request", "fetch_url", "read_file", "run_shell",
                 "analyze_data", "run_sql_query"):
        assert tool_registry.get(name) is not None, f"{name} missing"
