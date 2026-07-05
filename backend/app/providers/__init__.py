"""
LLM provider abstraction — Strategy + Factory pattern.

Each provider implements BaseLLMProvider (stream_completion, list_models).
The factory maps provider_type → implementation; adding a provider is one
class + one registry entry.
"""
from app.providers.base import BaseLLMProvider
from app.providers.factory import create_provider, PROVIDER_TYPES
