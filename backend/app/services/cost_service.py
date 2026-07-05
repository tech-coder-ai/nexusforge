"""
Token cost tracking.

Pricing table is configuration, not code: override via
capabilities_dir/../pricing.yaml or keep the sane defaults below.
Prices are USD per 1M tokens (input, output).
"""
from __future__ import annotations

import os

import yaml

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger("cost")

DEFAULT_PRICING: dict[str, tuple[float, float]] = {
    # model substring → (input $/1M, output $/1M)
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4-turbo": (10.00, 30.00),
    "gpt-3.5": (0.50, 1.50),
    "claude-3-5-haiku": (0.80, 4.00),
    "claude-sonnet": (3.00, 15.00),
    "claude-opus": (15.00, 75.00),
    "claude": (3.00, 15.00),
    "gemini-1.5-flash": (0.075, 0.30),
    "gemini-1.5-pro": (1.25, 5.00),
    "llama": (0.0, 0.0),   # local
    "mistral": (0.0, 0.0), # local
}

_custom: dict[str, tuple[float, float]] | None = None


def _load_custom() -> dict[str, tuple[float, float]]:
    global _custom
    if _custom is not None:
        return _custom
    path = os.path.join(os.path.dirname(settings.capabilities_dir) or ".", "pricing.yaml")
    _custom = {}
    if os.path.exists(path):
        try:
            with open(path) as f:
                raw = yaml.safe_load(f) or {}
            for model, prices in raw.items():
                _custom[model] = (float(prices["input"]), float(prices["output"]))
            log.info("Loaded custom pricing for %d models", len(_custom))
        except Exception as e:
            log.warning("Failed to load pricing.yaml: %s", e)
    return _custom


def estimate_cost(model: str | None, tokens_in: int, tokens_out: int) -> float:
    if not model:
        return 0.0
    model_lower = model.lower()
    table = {**DEFAULT_PRICING, **_load_custom()}
    for key, (p_in, p_out) in sorted(table.items(), key=lambda kv: -len(kv[0])):
        if key in model_lower:
            return round((tokens_in * p_in + tokens_out * p_out) / 1_000_000, 6)
    return 0.0
