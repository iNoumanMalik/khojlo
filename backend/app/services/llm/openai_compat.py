"""One adapter for every OpenAI-compatible chat API (OpenRouter, Gemini, Groq, DeepSeek, OpenAI)."""
from __future__ import annotations

import json

import httpx

from app.services.llm.base import ModelReply, ProviderError, ToolCall

_STANDARD_CALL_KEYS = {"id", "type", "function", "index"}


def _stringify_ids(content: str) -> str:
    """A JSON tool result with every "id" value turned into a string (other text unchanged)."""
    try:
        data = json.loads(content)
    except ValueError:
        return content

    def walk(v):
        if isinstance(v, dict):
            return {k: (str(x) if k == "id" and isinstance(x, int) else walk(x)) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        return v

    return json.dumps(walk(data), ensure_ascii=False)


class OpenAICompatProvider:
    def __init__(self, *, name: str, base_url: str, api_key: str, model: str,
                 extra: dict | None = None, string_ids: bool = False):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.extra = extra or {}  # provider-specific request fields, e.g. reasoning_effort
        # Cohere refuses a tool result whose "id" fields are numbers ("must be a string").
        self.string_ids = string_ids

    @staticmethod
    def _wire_messages(system: str, messages: list[dict], *,
                       string_ids: bool = False) -> list[dict]:
        wire: list[dict] = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "tool":
                content = _stringify_ids(m["content"]) if string_ids else m["content"]
                wire.append({"role": "tool", "tool_call_id": m["tool_call_id"],
                             "content": content})
            elif m["role"] == "assistant" and m.get("tool_calls"):
                wire.append({
                    "role": "assistant",
                    # "" not null: Cloudflare's gpt-oss refuses a null content (HTTP 400).
                    "content": m.get("content") or "",
                    "tool_calls": [
                        {**c.extra, "id": c.id, "type": "function",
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
            "messages": self._wire_messages(system, messages, string_ids=self.string_ids),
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
                    extra={k: v for k, v in c.items() if k not in _STANDARD_CALL_KEYS},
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
