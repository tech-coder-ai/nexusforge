"""
Agent orchestrator — the ReAct loop driving multi-turn tool use.

Flow per user message:
  1. Build conversation from persisted messages
  2. Stream LLM completion, forwarding text deltas to the client
  3. On tool_use: check approval policy → (maybe) wait for user approval →
     execute tool → append result → loop (bounded by max_agent_iterations)
  4. Persist final assistant message with usage + cost
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any, Callable, Coroutine

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.core.security import decrypt_secret
from app.models import Message, Provider, Session
from app.providers import create_provider
from app.repositories import PipelineRepository, ProviderRepository
from app.services.cost_service import estimate_cost
from app.tools import ExecutionContext, tool_registry

log = get_logger("agent")

SendFn = Callable[[dict], Coroutine[Any, Any, None]]

DEFAULT_SYSTEM_PROMPT = """You are NexusForge, an expert AI coding agent operating inside a user's workspace.
You can read/list files freely; writing files, editing files, running shell commands, and git commits require user approval.
Be concise. Prefer reading relevant files before proposing changes. Always explain what you are about to do before using approval-gated tools."""


class ApprovalGate:
    """Per-connection pending approval futures keyed by tool_call_id."""

    def __init__(self):
        self._pending: dict[str, asyncio.Future] = {}

    def create(self, tool_call_id: str) -> asyncio.Future:
        fut: asyncio.Future = asyncio.get_event_loop().create_future()
        self._pending[tool_call_id] = fut
        return fut

    def resolve(self, tool_call_id: str, approved: bool) -> bool:
        fut = self._pending.pop(tool_call_id, None)
        if fut and not fut.done():
            fut.set_result(approved)
            return True
        return False

    def cancel_all(self) -> None:
        for fut in self._pending.values():
            if not fut.done():
                fut.set_result(False)
        self._pending.clear()


class AgentRun:
    """One user-message → assistant-response cycle."""

    def __init__(self, db: AsyncSession, session: Session, send: SendFn, gate: ApprovalGate):
        self.db = db
        self.session = session
        self.send = send
        self.gate = gate
        self.cancelled = False

    def cancel(self):
        self.cancelled = True
        self.gate.cancel_all()

    async def run(self, user_content: str) -> None:
        # Persist user message
        user_msg = Message(session_id=self.session.id, role="user", content=user_content)
        self.db.add(user_msg)
        self.session.message_count += 1
        await self.db.commit()

        provider, model = await self._resolve_provider()
        if provider is None:
            await self._mock_response(user_content)
            return

        conversation = await self._build_conversation()
        system = await self._build_system_prompt()
        tools = tool_registry.llm_schemas(await self._enabled_tools())

        assistant_text: list[str] = []
        tool_call_records: list[dict] = []
        tokens_in = tokens_out = 0

        for iteration in range(settings.max_agent_iterations):
            if self.cancelled:
                break

            pending_tool_calls: list[dict] = []
            async for event in provider.stream_completion(
                conversation, model=model, tools=tools, system=system
            ):
                if self.cancelled:
                    break
                etype = event.get("type")
                if etype == "text_delta":
                    assistant_text.append(event["text"])
                    await self.send({"type": "text_delta", "delta": event["text"]})
                elif etype == "tool_use":
                    pending_tool_calls.append(event)
                elif etype == "usage":
                    tokens_in += event.get("input_tokens", 0)
                    tokens_out += event.get("output_tokens", 0)
                elif etype == "error":
                    await self.send({"type": "error", "message": event.get("message", "Provider error")})
                    break

            if not pending_tool_calls or self.cancelled:
                break

            # Record assistant turn with tool calls, then execute them
            conversation.append({
                "role": "assistant",
                "content": "".join(assistant_text) or None,
                "tool_calls": [{
                    "id": tc["id"], "type": "function",
                    "function": {"name": tc["name"], "arguments": json.dumps(tc.get("input", {}))},
                } for tc in pending_tool_calls],
            })

            for tc in pending_tool_calls:
                if self.cancelled:
                    break
                result_text = await self._execute_tool(tc, tool_call_records)
                conversation.append({
                    "role": "tool", "tool_call_id": tc["id"], "content": result_text,
                })
        else:
            await self.send({"type": "error",
                             "message": f"Stopped after {settings.max_agent_iterations} iterations"})

        # Persist assistant message
        final_text = "".join(assistant_text)
        cost = estimate_cost(model, tokens_in, tokens_out)
        assistant_msg = Message(
            session_id=self.session.id, role="assistant", content=final_text,
            tool_calls=tool_call_records, tokens_in=tokens_in, tokens_out=tokens_out,
            model_used=model,
        )
        self.db.add(assistant_msg)
        self.session.message_count += 1
        self.session.total_tokens_in += tokens_in
        self.session.total_tokens_out += tokens_out
        self.session.total_cost_usd += cost
        await self.db.commit()
        await self.db.refresh(assistant_msg)

        await self.send({"type": "message_complete", "message_id": assistant_msg.id,
                         "tokens_in": tokens_in, "tokens_out": tokens_out, "cost_usd": cost})

    async def _execute_tool(self, tc: dict, records: list[dict]) -> str:
        name, args = tc["name"], tc.get("input", {})
        tool_call_id = tc.get("id") or uuid.uuid4().hex
        record = {"id": tool_call_id, "name": name, "args": args, "status": "running"}
        records.append(record)

        needs_approval = tool_registry.requires_approval(name)
        if name in ("write_file", "edit_file") and not settings.require_write_approval:
            needs_approval = False
        if name == "run_shell" and not settings.require_shell_approval:
            needs_approval = True  # shell always gated unless explicitly disabled

        if needs_approval:
            await self.send({"type": "tool_approval_required", "tool_call_id": tool_call_id,
                             "tool_name": name, "args": args})
            record["status"] = "waiting_approval"
            approved = await self.gate.create(tool_call_id)
            if not approved:
                record["status"] = "denied"
                await self.send({"type": "tool_call_result", "tool_call_id": tool_call_id,
                                 "success": False, "result": "Denied by user"})
                return "The user denied this tool call."
            record["status"] = "running"

        await self.send({"type": "tool_call_start", "tool_call_id": tool_call_id,
                         "tool_name": name, "args": args})

        tool = tool_registry.get(name)
        if tool is None:
            record["status"] = "error"
            return f"Unknown tool: {name}"

        ctx = ExecutionContext(
            session_id=self.session.id, user_id=self.session.user_id,
            workspace_path=self.session.working_directory or settings.workspace_root,
        )
        result = await tool.execute(args, ctx)
        record["status"] = "done" if result.success else "error"
        record["result"] = (result.output or result.error or "")[:2000]

        await self.send({"type": "tool_call_result", "tool_call_id": tool_call_id,
                         "success": result.success,
                         "result": (result.output or result.error or "")[:8000]})
        return result.output if result.success else f"ERROR: {result.error}"

    async def _build_system_prompt(self) -> str:
        """Base prompt + session override + active capability specialist prompts."""
        from app.services.capability_registry import registry

        if self.session.system_prompt:
            parts = [self.session.system_prompt]
        else:
            parts = [DEFAULT_SYSTEM_PROMPT]

        for cap in await self._active_capabilities():
            manifest = registry.get(cap.id)
            if manifest and manifest.system_prompt:
                parts.append(manifest.system_prompt)
        return "\n\n".join(parts)

    async def _active_capabilities(self) -> list:
        from sqlalchemy import select

        from app.models import Capability

        rows = (await self.db.execute(select(Capability))).scalars().all()
        return [c for c in rows if c.is_active]

    async def _enabled_tools(self) -> set[str]:
        """Tool names granted by active capabilities (direct tools + requires_tools)."""
        from sqlalchemy import select

        from app.models import Capability
        from app.services.capability_registry import registry

        rows = (await self.db.execute(select(Capability))).scalars().all()
        if not rows:
            return set(tool_registry._tools.keys())

        enabled: set[str] = set()
        for cap in rows:
            if not cap.is_active:
                continue
            manifest = registry.get(cap.id)
            names: list[str] = []
            for tool in (cap.tools or []):
                name = tool.get("name") if isinstance(tool, dict) else tool
                if name:
                    names.append(name)
            if manifest:
                names.extend(manifest.requires_tools)
            for name in names:
                if tool_registry.get(name):
                    enabled.add(name)
        return enabled

    async def _build_conversation(self) -> list[dict]:
        from sqlalchemy import select
        stmt = (select(Message).where(Message.session_id == self.session.id)
                .order_by(Message.created_at.asc()).limit(100))
        messages = (await self.db.execute(stmt)).scalars().all()
        convo = []
        for m in messages:
            if m.role in ("user", "assistant") and m.content:
                convo.append({"role": m.role, "content": m.content})
        return convo

    async def _resolve_provider(self):
        pipelines = PipelineRepository(self.db)
        providers = ProviderRepository(self.db)
        pipeline = await pipelines.get_default(self.session.user_id)
        if pipeline is None or not pipeline.main_provider_id:
            return None, None
        record: Provider | None = await providers.get(pipeline.main_provider_id)
        if record is None or not record.is_active:
            return None, None
        api_key = decrypt_secret(record.api_key_encrypted) if record.api_key_encrypted else None
        provider = create_provider(record.provider_type, api_key=api_key, base_url=record.base_url)
        return provider, pipeline.main_model

    async def _mock_response(self, user_content: str) -> None:
        """No provider configured — helpful onboarding response instead of an error."""
        text = ("No LLM provider is configured yet. Open **Settings → Providers** to add one "
                "(OpenAI, Anthropic, Ollama, or any OpenAI-compatible endpoint), then set your "
                "**Main** model in **Settings → Pipeline**. After that I can help with: "
                f"_{user_content[:80]}_")
        for chunk in text.split(" "):
            await self.send({"type": "text_delta", "delta": chunk + " "})
            await asyncio.sleep(0.01)
        msg = Message(session_id=self.session.id, role="assistant", content=text)
        self.db.add(msg)
        self.session.message_count += 1
        await self.db.commit()
        await self.db.refresh(msg)
        await self.send({"type": "message_complete", "message_id": msg.id})
