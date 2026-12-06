"""One adapter for every OpenAI-compatible chat API (OpenRouter, Gemini, Groq, DeepSeek, OpenAI)."""
from __future__ import annotations

import json

import httpx

from app.services.llm.base import ModelReply, ProviderError, ToolCall


class OpenAICompatProvider:
    def __init__(self, *, name: str, base_url: str, api_key: str, model: str,
                 extra: dict | None = None):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.extra = extra or {}  # provider-specific request fields, e.g. reasoning_effort

    @staticmethod
    def _wire_messages(system: str, messages: list[dict]) -> list[dict]:
        wire: list[dict] = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "tool":
                wire.append({"role": "tool", "tool_call_id": m["tool_call_id"],
                             "content": m["content"]})
            elif m["role"] == "assistant" and m.get("tool_calls"):
                wire.append({
                    "role": "assistant",
                    "content": m.get("content") or None,
                    "tool_calls": [
                        {"id": c.id, "type": "function",
                         "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                        for c in m["tool_calls"]
                    ],
                })
            else:
                wire.append({"role": m["role"], "content": m["content"]})
        return wire

    def complete(self, *, system: str, messages: list[dict], tools: list[dict],
                 max_tokens: int, timeout: float) -> ModelReply:
        body = {
            "model": self.model,
            "messages": self._wire_messages(system, messages),
            "max_tokens": max_tokens,
            "tools": [{"type": "function", "function": t} for t in tools],
            **self.extra,
        }
        try:
            r = httpx.post(
                f"{self.base_url}/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            raise ProviderError(f"{type(exc).__name__}") from exc
        if r.status_code != 200:
            raise ProviderError(f"HTTP {r.status_code}: {r.text[:200]}")
        try:
            data = r.json()
            msg = data["choices"][0]["message"]
            calls = [
                ToolCall(
                    id=c["id"],
                    name=c["function"]["name"],
                    arguments=json.loads(c["function"].get("arguments") or "{}"),
                )
                for c in (msg.get("tool_calls") or [])
            ]
            usage = data.get("usage") or {}
            return ModelReply(
                text=(msg.get("content") or "").strip(),
                tool_calls=calls,
                input_tokens=int(usage.get("prompt_tokens") or 0),
                output_tokens=int(usage.get("completion_tokens") or 0),
                provider=self.name,
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError("unusable response") from exc
