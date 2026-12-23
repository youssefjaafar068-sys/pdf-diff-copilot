"""Compatibility facade for the LLM layer.

``app.main`` imports ``llm`` as a module-level handle; keeping this thin
re-export module lets both ``from . import llm`` and direct imports from
``app.llm_client`` work seamlessly, and gives tests a single place to patch.
"""
from __future__ import annotations

from . import llm_client
from .llm_client import (
    LLMClient,
    LLMError,
    LLMResult,
    SYSTEM_TEMPLATE,
    Usage,
    build_messages,
    estimate_tokens,
)

__all__ = [
    "LLMClient",
    "LLMError",
    "LLMResult",
    "SYSTEM_TEMPLATE",
    "Usage",
    "build_messages",
    "estimate_tokens",
    "get_client",
    "reset_client",
]


def get_client() -> LLMClient:
    """Delegate dynamically so patching ``app.llm_client.get_client`` takes effect."""
    return llm_client.get_client()


def reset_client() -> None:
    return llm_client.reset_client()
