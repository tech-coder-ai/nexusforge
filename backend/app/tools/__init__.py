"""
Tool registry — the tools the agent can actually execute.

Each tool implements BaseTool. The registry maps tool name → instance and
provides LLM-compatible schemas. Tools marked requires_approval trigger the
approval flow in the WebSocket handler.
"""
from __future__ import annotations

from app.core.config import settings
from app.tools.base import BaseTool, ExecutionContext, ToolResult
from app.tools.data_tool import AnalyzeDataTool, RunSqlQueryTool
from app.tools.bash_tool import BashTool
from app.tools.filesystem_tool import ReadFileTool, WriteFileTool, EditFileTool, ListDirectoryTool
from app.tools.git_tool import GitStatusTool, GitDiffTool, GitLogTool, GitCommitTool
from app.tools.web_tool import FetchUrlTool, WebSearchTool, HttpRequestTool


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.get_schema()["name"]] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def llm_schemas(self, enabled_capability_tools: set[str] | None = None) -> list[dict]:
        tools = self._tools.values()
        if enabled_capability_tools is not None:
            tools = [t for t in tools if t.get_schema()["name"] in enabled_capability_tools]
        return [t.to_llm_schema() for t in tools]

    def requires_approval(self, name: str) -> bool:
        tool = self.get(name)
        return bool(tool and tool.requires_approval)


tool_registry = ToolRegistry()


def load_builtin_tools() -> None:
    for tool in (
        ReadFileTool(), ListDirectoryTool(),
        WriteFileTool(), EditFileTool(),
        BashTool(),
        GitStatusTool(), GitDiffTool(), GitLogTool(), GitCommitTool(),
        FetchUrlTool(), WebSearchTool(), HttpRequestTool(),
        AnalyzeDataTool(), RunSqlQueryTool(),
    ):
        tool_registry.register(tool)
