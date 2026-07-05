"""Base Tool - all tools implement this contract"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ToolResult:
    success: bool
    output: str
    metadata: dict = field(default_factory=dict)
    error: str | None = None


@dataclass
class ExecutionContext:
    session_id: str
    user_id: str
    workspace_path: str | None
    project_id: str | None = None


class BaseTool(ABC):
    tool_id: str = "base"
    display_name: str = "Base Tool"
    description: str = ""
    requires_approval: bool = False
    ui_renderer: str | None = None  # Angular component name for custom rendering

    def __init__(self, config: dict = None):
        self.config = config or {}

    @abstractmethod
    def get_schema(self) -> dict:
        """Return OpenAI function-calling compatible schema"""
        ...

    @abstractmethod
    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        ...

    def to_llm_schema(self) -> dict:
        schema = self.get_schema()
        return {
            "type": "function",
            "function": {
                "name": schema["name"],
                "description": schema["description"],
                "parameters": schema.get("parameters", {}),
            },
        }
