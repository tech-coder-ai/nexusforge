"""Shell execution — timeboxed, workspace-scoped, approval-gated."""
from __future__ import annotations

import asyncio

from app.core.config import settings
from app.tools.base import BaseTool, ExecutionContext, ToolResult

BLOCKED_PATTERNS = ("rm -rf /", "mkfs", ":(){", "> /dev/sda", "dd if=")


class BashTool(BaseTool):
    tool_id = "run_shell"
    requires_approval = True

    def get_schema(self) -> dict:
        return {
            "name": "run_shell",
            "description": (
                "Run a shell command in the session workspace. "
                f"Timeout {settings.max_shell_timeout_seconds}s. Requires user approval."
            ),
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
        }

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        command = input.get("command", "")
        lowered = command.lower()
        if any(p in lowered for p in BLOCKED_PATTERNS):
            return ToolResult(success=False, output="", error="Command blocked by safety policy")
        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                cwd=context.workspace_path or settings.workspace_root,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            try:
                stdout, _ = await asyncio.wait_for(
                    proc.communicate(), timeout=settings.max_shell_timeout_seconds
                )
            except asyncio.TimeoutError:
                proc.kill()
                return ToolResult(success=False, output="",
                                  error=f"Timed out after {settings.max_shell_timeout_seconds}s")
            output = stdout.decode("utf-8", errors="replace")[:32_000]
            return ToolResult(success=proc.returncode == 0, output=output,
                              metadata={"returncode": proc.returncode})
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
