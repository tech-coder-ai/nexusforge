"""Provider factory — single place mapping provider_type → implementation."""
from __future__ import annotations

from app.core.exceptions import ValidationFailedError
from app.providers.anthropic_provider import AnthropicProvider
from app.providers.base import BaseLLMProvider
from app.providers.ollama_provider import OllamaProvider
from app.providers.openai_provider import OpenAIProvider

PROVIDER_TYPES: dict[str, type[BaseLLMProvider]] = {
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
    "ollama": OllamaProvider,
    "openai_compatible": OpenAIProvider,  # same wire protocol, custom base_url
    "gemini": OpenAIProvider,             # via OpenAI-compatible endpoint
}


def create_provider(provider_type: str, api_key: str | None = None,
                    base_url: str | None = None) -> BaseLLMProvider:
    cls = PROVIDER_TYPES.get(provider_type)
    if cls is None:
        raise ValidationFailedError(f"Unknown provider type: {provider_type}")
    return cls({"api_key": api_key, "base_url": base_url})
