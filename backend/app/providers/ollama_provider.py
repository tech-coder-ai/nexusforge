"""Ollama Provider - local LLM inference"""
import json
from typing import AsyncGenerator
from app.providers.base import BaseLLMProvider


class OllamaProvider(BaseLLMProvider):
    provider_id = "ollama"
    display_name = "Ollama (Local)"
    description = "Run models locally with Ollama"
    supported_models = ["llama3.2", "qwen2.5-coder", "codellama", "mistral"]

    def _setup(self, config: dict):
        self.base_url = config.get("base_url", "http://localhost:11434")

    async def stream_completion(
        self,
        messages: list[dict],
        model: str,
        tools: list[dict] | None = None,
        system: str | None = None,
        **kwargs,
    ) -> AsyncGenerator[dict, None]:
        try:
            import httpx
            all_messages = []
            if system:
                all_messages.append({"role": "system", "content": system})
            all_messages.extend(messages)

            params = {"model": model, "messages": all_messages, "stream": True}
            if tools:
                params["tools"] = tools

            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/api/chat",
                    json=params,
                ) as response:
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        msg = data.get("message", {})
                        content = msg.get("content", "")
                        if content:
                            yield {"type": "text_delta", "text": content}

                        tool_calls = msg.get("tool_calls", [])
                        for tc in tool_calls:
                            fn = tc.get("function", {})
                            yield {
                                "type": "tool_use",
                                "id": tc.get("id", f"call_{fn.get('name')}"),
                                "name": fn.get("name", ""),
                                "input": fn.get("arguments", {}),
                            }

                        if data.get("done"):
                            yield {
                                "type": "usage",
                                "input_tokens": data.get("prompt_eval_count", 0),
                                "output_tokens": data.get("eval_count", 0),
                            }
                            yield {"type": "done"}
                            return

        except Exception as e:
            yield {"type": "error", "message": str(e)}

    async def list_models(self) -> list[dict]:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                data = response.json()
                return [
                    {"id": m["name"], "name": m["name"], "context_length": 32768}
                    for m in data.get("models", [])
                ]
        except Exception:
            return [
                {"id": "llama3.2", "name": "Llama 3.2", "context_length": 32768},
            ]
