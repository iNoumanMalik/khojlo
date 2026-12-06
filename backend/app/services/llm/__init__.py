"""A small, provider-neutral way to call a chat model with tools.

Used by Kai (Module 7); the Module 8 classifier can reuse it. Providers are tried in the
order given (a chain), so one provider being down or rate-limited doesn't stop Kai.
"""
from app.services.llm.base import (
    AllProvidersFailed,
    LlmProvider,
    ModelReply,
    ProviderChain,
    ProviderError,
    ToolCall,
)
from app.services.llm.factory import build_chain

__all__ = [
    "AllProvidersFailed",
    "LlmProvider",
    "ModelReply",
    "ProviderChain",
    "ProviderError",
    "ToolCall",
    "build_chain",
]
