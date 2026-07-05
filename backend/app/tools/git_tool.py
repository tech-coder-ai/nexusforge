"""Git tools — read operations free, commit gated by approval."""
from __future__ import annotations

import asyncio

from app.tools.base import BaseTool, ExecutionContext, ToolResult


async def _git(args: list[str], cwd: str | None) -> tuple[int, str]:
    proc = await asyncio.create_subprocess_exec(
        "git", *args, cwd=cwd,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
    )
    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
    return proc.returncode or 0, stdout.decode("utf-8", errors="replace")[:16_000]


class GitStatusTool(BaseTool):
    tool_id = "git_status"

    def get_schema(self) -> dict:
        return {"name": "git_status", "description": "Show git working tree status.",
                "parameters": {"type": "object", "properties": {}, "required": []}}

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        code, out = await _git(["status", "--short", "--branch"], context.workspace_path)
        return ToolResult(success=code == 0, output=out)


class GitDiffTool(BaseTool):
    tool_id = "git_diff"

    def get_schema(self) -> dict:
        return {"name": "git_diff", "description": "Show unstaged changes (or staged with staged=true).",
                "parameters": {"type": "object",
                               "properties": {"staged": {"type": "boolean", "default": False},
                                              "path": {"type": "string"}},
                               "required": []}}

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        args = ["diff"]
        if input.get("staged"):
            args.append("--cached")
        if input.get("path"):
            args += ["--", input["path"]]
        code, out = await _git(args, context.workspace_path)
        return ToolResult(success=code == 0, output=out or "(no changes)")


class GitLogTool(BaseTool):
    tool_id = "git_log"

    def get_schema(self) -> dict:
        return {"name": "git_log", "description": "Show recent commit history.",
                "parameters": {"type": "object",
                               "properties": {"limit": {"type": "integer", "default": 10}},
                               "required": []}}

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        n = min(int(input.get("limit", 10)), 50)
        code, out = await _git(["log", f"-{n}", "--oneline", "--decorate"], context.workspace_path)
        return ToolResult(success=code == 0, output=out)


class GitCommitTool(BaseTool):
    tool_id = "git_commit"
    requires_approval = True

    def get_schema(self) -> dict:
        return {"name": "git_commit",
                "description": "Stage all changes and commit with a message. Requires approval.",
                "parameters": {"type": "object",
                               "properties": {"message": {"type": "string"}},
                               "required": ["message"]}}

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        code, out = await _git(["add", "-A"], context.workspace_path)
        if code != 0:
            return ToolResult(success=False, output=out, error="git add failed")
        code, out = await _git(["commit", "-m", input["message"]], context.workspace_path)
        return ToolResult(success=code == 0, output=out)
