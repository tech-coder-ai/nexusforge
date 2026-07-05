"""
WebSocket endpoint — real-time agent chat.

Protocol (client → server):
  {type: "user_message", content: "..."}
  {type: "tool_approval", tool_call_id: "...", approved: true|false}
  {type: "stop"}
  {type: "ping"}

Server → client:
  text_delta | message_complete | tool_call_start | tool_call_result |
  tool_approval_required | error | pong
"""
from __future__ import annotations

import asyncio
import json

from fastapi import WebSocket, WebSocketDisconnect

from app.core.logging import get_logger
from app.core.security import decode_token
from app.database import SessionLocal
from app.repositories import SessionRepository, UserRepository
from app.services.agent_orchestrator import AgentRun, ApprovalGate

log = get_logger("ws")


async def websocket_session_endpoint(websocket: WebSocket, session_id: str, token: str = ""):
    # ── Authenticate before accepting ────────────────────────────
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        await websocket.close(code=4401, reason="Unauthorized")
        return

    async with SessionLocal() as db:
        user = await UserRepository(db).get(payload["sub"])
        session = await SessionRepository(db).get(session_id)
        if user is None or session is None or (session.user_id != user.id and user.role != "admin"):
            await websocket.close(code=4404, reason="Session not found")
            return

    await websocket.accept()
    log.info("WS connected: session=%s user=%s", session_id[:8], user.username)

    gate = ApprovalGate()
    current_run: AgentRun | None = None
    current_task: asyncio.Task | None = None

    async def send(event: dict) -> None:
        try:
            await websocket.send_text(json.dumps(event, default=str))
        except Exception:
            pass

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await send({"type": "error", "message": "Invalid JSON"})
                continue

            mtype = msg.get("type")

            if mtype == "ping":
                await send({"type": "pong"})

            elif mtype == "user_message":
                content = (msg.get("content") or "").strip()
                if not content:
                    continue
                if current_task and not current_task.done():
                    await send({"type": "error", "message": "Agent is already running; send 'stop' first"})
                    continue

                async def run_agent(content=content):
                    nonlocal current_run
                    async with SessionLocal() as run_db:
                        run_session = await SessionRepository(run_db).get(session_id)
                        current_run = AgentRun(run_db, run_session, send, gate)
                        try:
                            await current_run.run(content)
                        except Exception as e:
                            log.exception("Agent run failed")
                            await send({"type": "error", "message": f"Agent error: {e}"})

                current_task = asyncio.create_task(run_agent())

            elif mtype == "tool_approval":
                gate.resolve(msg.get("tool_call_id", ""), bool(msg.get("approved")))

            elif mtype == "stop":
                if current_run:
                    current_run.cancel()
                await send({"type": "message_complete", "stopped": True})

    except WebSocketDisconnect:
        log.info("WS disconnected: session=%s", session_id[:8])
    finally:
        if current_run:
            current_run.cancel()
        if current_task and not current_task.done():
            current_task.cancel()
