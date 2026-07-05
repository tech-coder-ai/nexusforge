"""Tests for skill capabilities — prompts, tool deps, and data/SQL tools."""
import pytest

from app.services.agent_orchestrator import AgentRun, ApprovalGate, DEFAULT_SYSTEM_PROMPT
from app.tools.data_tool import AnalyzeDataTool, RunSqlQueryTool
from app.tools.base import ExecutionContext


@pytest.mark.asyncio
async def test_test_generator_grants_code_tools(client, auth_headers):
    """Enabling Test Generator alone should grant file tools via requires_tools."""
    from app.database import SessionLocal
    from app.models import Capability as CapModel, Session as SessionModel
    from app.repositories import SessionRepository, UserRepository

    # Disable tool-only capabilities, enable test-generator
    caps = (await client.get("/api/capabilities", headers=auth_headers)).json()
    for cap in caps:
        active = cap["id"] == "test-generator"
        await client.put(f"/api/capabilities/{cap['id']}", headers=auth_headers,
                         json={"is_active": active})

    async with SessionLocal() as db:
        user = await UserRepository(db).get_by_username("admin")
        session = await SessionRepository(db).create(user_id=user.id, title="skill-test")
        run = AgentRun(db, session, send=lambda e: None, gate=ApprovalGate())
        tools = await run._enabled_tools()
        assert "read_file" in tools
        assert "write_file" in tools
        assert "run_shell" in tools

    # Restore all capabilities
    for cap in caps:
        await client.put(f"/api/capabilities/{cap['id']}", headers=auth_headers,
                         json={"is_active": True})


@pytest.mark.asyncio
async def test_sql_agent_grants_run_sql_query(client, auth_headers):
    from app.database import SessionLocal
    from app.repositories import SessionRepository, UserRepository

    caps = (await client.get("/api/capabilities", headers=auth_headers)).json()
    for cap in caps:
        active = cap["id"] == "sql-agent"
        await client.put(f"/api/capabilities/{cap['id']}", headers=auth_headers,
                         json={"is_active": active})

    async with SessionLocal() as db:
        user = await UserRepository(db).get_by_username("admin")
        session = await SessionRepository(db).create(user_id=user.id, title="sql-test")
        run = AgentRun(db, session, send=lambda e: None, gate=ApprovalGate())
        tools = await run._enabled_tools()
        assert "run_sql_query" in tools
        assert "read_file" in tools

    for cap in caps:
        await client.put(f"/api/capabilities/{cap['id']}", headers=auth_headers,
                         json={"is_active": True})


@pytest.mark.asyncio
async def test_active_capability_injects_system_prompt(client, auth_headers):
    from app.database import SessionLocal
    from app.repositories import SessionRepository, UserRepository

    caps = (await client.get("/api/capabilities", headers=auth_headers)).json()
    for cap in caps:
        active = cap["id"] == "diagram-generator"
        await client.put(f"/api/capabilities/{cap['id']}", headers=auth_headers,
                         json={"is_active": active})

    async with SessionLocal() as db:
        user = await UserRepository(db).get_by_username("admin")
        session = await SessionRepository(db).create(user_id=user.id, title="prompt-test")
        run = AgentRun(db, session, send=lambda e: None, gate=ApprovalGate())
        prompt = await run._build_system_prompt()
        assert "Diagram Generator (active)" in prompt
        assert "mermaid" in prompt.lower()

    for cap in caps:
        await client.put(f"/api/capabilities/{cap['id']}", headers=auth_headers,
                         json={"is_active": True})


@pytest.mark.asyncio
async def test_analyze_data_csv(tmp_path):
    csv_file = tmp_path / "data.csv"
    csv_file.write_text("name,score\nalice,10\nbob,20\n,30\n")
    tool = AnalyzeDataTool()
    ctx = ExecutionContext(session_id="s", user_id="u", workspace_path=str(tmp_path))
    result = await tool.execute({"path": "data.csv"}, ctx)
    assert result.success
    assert "Rows: 3" in result.output
    assert "name" in result.output
    assert "score" in result.output


@pytest.mark.asyncio
async def test_run_sql_query_select(tmp_path):
    import sqlite3

    db = tmp_path / "test.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE users (id INTEGER, name TEXT)")
    conn.executemany("INSERT INTO users VALUES (?, ?)", [(1, "alice"), (2, "bob")])
    conn.commit()
    conn.close()

    tool = RunSqlQueryTool()
    ctx = ExecutionContext(session_id="s", user_id="u", workspace_path=str(tmp_path))
    ok = await tool.execute({"database_path": "test.db", "query": "SELECT * FROM users"}, ctx)
    assert ok.success
    assert "alice" in ok.output
    assert "bob" in ok.output

    blocked = await tool.execute(
        {"database_path": "test.db", "query": "DELETE FROM users"}, ctx
    )
    assert not blocked.success
    assert "read-only" in (blocked.error or "").lower()


@pytest.mark.asyncio
async def test_skill_capabilities_have_prompts():
    from app.services.capability_registry import BUILTIN_CAPABILITIES

    skill_ids = {
        "test-generator", "doc-writer", "code-reviewer",
        "sql-agent", "data-analyst", "diagram-generator",
    }
    for cap in BUILTIN_CAPABILITIES:
        if cap.id in skill_ids:
            assert cap.system_prompt, f"{cap.id} missing system_prompt"
            assert "Prompt-level skill" not in cap.description
