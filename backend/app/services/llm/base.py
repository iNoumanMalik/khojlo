"""Neutral types for a chat model with tool calling.

Messages are plain dicts in one neutral shape:
  {"role": "user" | "assistant", "content": str, "tool_calls": [ToolCall, ...]?}
  {"role": "tool", "tool_call_id": str, "name": str, "content": str}
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

log = logging.getLogger("uvicorn.error")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class ModelReply:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    provider: str = ""


class ProviderError(Exception):
    """One provider couldn't answer (timeout, rate limit, 5xx, bad key, unusable output)."""


class AllProvidersFailed(Exception):
    """Every provider in the chain failed for this request."""


class LlmProvider(Protocol):
    name: str

    def complete(
        self,
        *,
        system: str,
        messages: list[dict],
        tools: list[dict],
        max_tokens: int,
        timeout: float,
    ) -> ModelReply: ...


class ProviderChain:
    """Tries each provider in order and returns the first answer."""

    name = "chain"

    def __init__(self, providers: list[LlmProvider]):
        self.providers = providers

    def __bool__(self) -> bool:
        return bool(self.providers)

    def complete(self, **kwargs) -> ModelReply:
        for provider in self.providers:
            try:
                reply = provider.complete(**kwargs)
            except ProviderError as exc:
                log.warning("Kai provider %s failed: %s", provider.name, exc)
                continue
            reply.provider = reply.provider or provider.name
            return reply
        raise AllProvidersFailed("no provider could answer")
