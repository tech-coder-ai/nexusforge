"""
Filesystem tools — granular, workspace-sandboxed.

Security: every path resolves inside the session workspace; traversal
outside is rejected. Write operations require approval.
"""
from __future__ import annotations

import pathlib

from app.core.config import settings
from app.tools.base import BaseTool, ExecutionContext, ToolResult

IGNORED_PARTS = {".git", "node_modules", "__pycache__", ".venv", "dist", ".angular"}
MAX_READ_BYTES = 512 * 1024


def resolve_in_workspace(path: str, workspace: str | None) -> pathlib.Path:
    base = pathlib.Path(workspace or settings.workspace_root).resolve()
    base.mkdir(parents=True, exist_ok=True)
    target = (base / path).resolve()
    if not str(target).startswith(str(base)):
        raise ValueError(f"Path '{path}' escapes the workspace")
    return target


class ReadFileTool(BaseTool):
    tool_id = "read_file"
    requires_approval = False

    def get_schema(self) -> dict:
        return {
            "name": "read_file",
            "description": "Read a text file from the workspace. Returns up to 512KB.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Relative file path"}},
                "required": ["path"],
            },
        }

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        try:
            target = resolve_in_workspace(input["path"], context.workspace_path)
            if not target.is_file():
                return ToolResult(success=False, output="", error=f"Not a file: {input['path']}")
            data = target.read_bytes()[:MAX_READ_BYTES]
            return ToolResult(success=True, output=data.decode("utf-8", errors="replace"))
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))


class ListDirectoryTool(BaseTool):
    tool_id = "list_directory"
    requires_approval = False

    def get_schema(self) -> dict:
        return {
            "name": "list_directory",
            "description": "List files and directories at a path (non-recursive by default).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative directory path", "default": "."},
                    "recursive": {"type": "boolean", "default": False},
                },
                "required": [],
            },
        }

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        try:
            target = resolve_in_workspace(input.get("path", "."), context.workspace_path)
            if not target.is_dir():
                return ToolResult(success=False, output="", error="Not a directory")
            lines = []
            it = target.rglob("*") if input.get("recursive") else target.iterdir()
            for p in sorted(it):
                if any(part in IGNORED_PARTS for part in p.parts):
                    continue
                marker = "d" if p.is_dir() else "f"
                lines.append(f"[{marker}] {p.relative_to(target)}")
                if len(lines) >= 500:
                    lines.append("… truncated")
                    break
            return ToolResult(success=True, output="\n".join(lines) or "(empty)")
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))


class WriteFileTool(BaseTool):
    tool_id = "write_file"
    requires_approval = True  # gated by settings.require_write_approval at runtime

    def get_schema(self) -> dict:
        return {
            "name": "write_file",
            "description": "Create or overwrite a text file in the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        }

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        try:
            target = resolve_in_workspace(input["path"], context.workspace_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(input["content"], encoding="utf-8")
            return ToolResult(success=True, output=f"Wrote {len(input['content'])} bytes to {input['path']}")
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))


class EditFileTool(BaseTool):
    tool_id = "edit_file"
    requires_approval = True

    def get_schema(self) -> dict:
        return {
            "name": "edit_file",
            "description": "Replace an exact string in a file (must match exactly once).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_str": {"type": "string"},
                    "new_str": {"type": "string"},
                },
                "required": ["path", "old_str", "new_str"],
            },
        }

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        try:
            target = resolve_in_workspace(input["path"], context.workspace_path)
            text = target.read_text(encoding="utf-8")
            occurrences = text.count(input["old_str"])
            if occurrences == 0:
                return ToolResult(success=False, output="", error="old_str not found")
            if occurrences > 1:
                return ToolResult(success=False, output="", error=f"old_str matches {occurrences} times; must be unique")
            target.write_text(text.replace(input["old_str"], input["new_str"], 1), encoding="utf-8")
            return ToolResult(success=True, output=f"Edited {input['path']}")
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
