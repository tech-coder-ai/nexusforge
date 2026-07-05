"""Anthropic Claude Provider"""
import os
from typing import AsyncGenerator
from app.providers.base import BaseLLMProvider


class AnthropicProvider(BaseLLMProvider):
    provider_id = "anthropic"
    display_name = "Anthropic"
    description = "Claude 3.5, Claude 4 series models"
    supported_models = ["claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022", "claude-opus-4-5"]

    def _setup(self, config: dict):
        self.api_key = config.get("api_key") or os.getenv("ANTHROPIC_API_KEY", "")

    async def stream_completion(
        self,
        messages: list[dict],
        model: str,
        tools: list[dict] | None = None,
        system: str | None = None,
        **kwargs,
    ) -> AsyncGenerator[dict, None]:
        try:
            import anthropic
            client = anthropic.AsyncAnthropic(api_key=self.api_key)

            # Convert OpenAI-style tool schema to Anthropic format
            anthropic_tools = None
            if tools:
                anthropic_tools = []
                for t in tools:
                    fn = t.get("function", t)
                    anthropic_tools.append({
                        "name": fn["name"],
                        "description": fn.get("description", ""),
                        "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
                    })

            params = {
                "model": model,
                "max_tokens": 8096,
                "messages": messages,
            }
            if system:
                params["system"] = system
            if anthropic_tools:
                params["tools"] = anthropic_tools

            async with client.messages.stream(**params) as stream:
                async for event in stream:
                    if event.type == "content_block_delta":
                        if hasattr(event.delta, "text"):
                            yield {"type": "text_delta", "text": event.delta.text}
                        elif hasattr(event.delta, "partial_json"):
                            pass  # accumulated by stream

                    elif event.type == "content_block_stop":
                        block = stream.current_message_snapshot.content
                        for b in block:
                            if b.type == "tool_use":
                                yield {
                                    "type": "tool_use",
                                    "id": b.id,
                                    "name": b.name,
                                    "input": b.input,
                                }

                    elif event.type == "message_delta" and hasattr(event, "usage"):
                        yield {
                            "type": "usage",
                            "input_tokens": getattr(event.usage, "input_tokens", 0),
                            "output_tokens": getattr(event.usage, "output_tokens", 0),
                        }

            yield {"type": "done"}

        except Exception as e:
            yield {"type": "error", "message": str(e)}

    async def list_models(self) -> list[dict]:
        return [
            {"id": "claude-opus-4-5", "name": "Claude Opus 4.5", "context_length": 200000},
            {"id": "claude-3-5-sonnet-20241022", "name": "Claude 3.5 Sonnet", "context_length": 200000},
            {"id": "claude-3-5-haiku-20241022", "name": "Claude 3.5 Haiku", "context_length": 200000},
        ]
