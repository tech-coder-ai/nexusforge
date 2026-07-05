"""OpenAI LLM Provider"""
import os
from typing import AsyncGenerator
from app.providers.base import BaseLLMProvider


class OpenAIProvider(BaseLLMProvider):
    provider_id = "openai"
    display_name = "OpenAI"
    description = "GPT-4o, GPT-4o mini, o1, o3 series models"
    supported_models = ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "o1-mini", "o3-mini"]

    def _setup(self, config: dict):
        self.api_key = config.get("api_key") or os.getenv("OPENAI_API_KEY", "")
        self.base_url = config.get("base_url")

    async def stream_completion(
        self,
        messages: list[dict],
        model: str,
        tools: list[dict] | None = None,
        system: str | None = None,
        **kwargs,
    ) -> AsyncGenerator[dict, None]:
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)

            # Build messages with system prepended if provided
            full_messages = []
            if system:
                full_messages.append({"role": "system", "content": system})
            full_messages.extend(messages)

            params = {
                "model": model,
                "messages": full_messages,
                "stream": True,
                "stream_options": {"include_usage": True},
            }
            if tools:
                params["tools"] = tools
                params["tool_choice"] = "auto"

            stream = await client.chat.completions.create(**params)

            current_tool_calls: dict = {}

            async for chunk in stream:
                delta = chunk.choices[0].delta if chunk.choices else None

                if chunk.usage:
                    yield {
                        "type": "usage",
                        "input_tokens": chunk.usage.prompt_tokens,
                        "output_tokens": chunk.usage.completion_tokens,
                    }

                if delta is None:
                    continue

                if delta.content:
                    yield {"type": "text_delta", "text": delta.content}

                if delta.tool_calls:
                    for tc in delta.tool_calls:
                        idx = tc.index
                        if idx not in current_tool_calls:
                            current_tool_calls[idx] = {
                                "id": tc.id or "",
                                "name": tc.function.name or "" if tc.function else "",
                                "arguments": "",
                            }
                        if tc.id:
                            current_tool_calls[idx]["id"] = tc.id
                        if tc.function:
                            if tc.function.name:
                                current_tool_calls[idx]["name"] = tc.function.name
                            if tc.function.arguments:
                                current_tool_calls[idx]["arguments"] += tc.function.arguments

                if chunk.choices and chunk.choices[0].finish_reason == "tool_calls":
                    import json
                    for tc in current_tool_calls.values():
                        try:
                            parsed_input = json.loads(tc["arguments"]) if tc["arguments"] else {}
                        except json.JSONDecodeError:
                            parsed_input = {"raw": tc["arguments"]}
                        yield {
                            "type": "tool_use",
                            "id": tc["id"],
                            "name": tc["name"],
                            "input": parsed_input,
                        }
                    current_tool_calls.clear()

            yield {"type": "done"}

        except Exception as e:
            yield {"type": "error", "message": str(e)}

    async def list_models(self) -> list[dict]:
        return [
            {"id": "gpt-4o", "name": "GPT-4o", "context_length": 128000},
            {"id": "gpt-4o-mini", "name": "GPT-4o Mini", "context_length": 128000},
            {"id": "gpt-4-turbo", "name": "GPT-4 Turbo", "context_length": 128000},
            {"id": "o1-mini", "name": "o1 Mini", "context_length": 128000},
        ]
