"""Base LLM Provider - all providers implement this contract"""
from abc import ABC, abstractmethod
from typing import AsyncGenerator


class BaseLLMProvider(ABC):
    provider_id: str = "base"
    display_name: str = "Base Provider"
    description: str = ""
    supported_models: list[str] = []

    def __init__(self, config: dict):
        self.config = config
        self._setup(config)

    def _setup(self, config: dict):
        """Override to initialize provider-specific state"""
        pass

    @abstractmethod
    async def stream_completion(
        self,
        messages: list[dict],
        model: str,
        tools: list[dict] | None = None,
        system: str | None = None,
        **kwargs,
    ) -> AsyncGenerator[dict, None]:
        """
        Yield events:
          {"type": "text_delta", "text": "..."}
          {"type": "tool_use", "id": "...", "name": "...", "input": {...}}
          {"type": "usage", "input_tokens": 0, "output_tokens": 0}
          {"type": "error", "message": "..."}
          {"type": "done"}
        """
        ...

    @abstractmethod
    async def list_models(self) -> list[dict]:
        """Return list of {"id": "...", "name": "...", "context_length": 0}"""
        ...

    async def health_check(self) -> bool:
        try:
            models = await self.list_models()
            return len(models) > 0
        except Exception:
            return False
