"""A stand-in model for tests and offline development: no network, no key.

Default behaviour: search for the user's words, then cite the first result. Pass `script`
(a list of ModelReply or callables) to play exact replies instead.
"""
from __future__ import annotations

import json

from app.services.llm import ModelReply, ToolCall


class FakeKai:
    name = "fake"

    def __init__(self, script: list | None = None):
        self.script = list(script) if script is not None else None
        self.calls: list[dict] = []  # what the service sent, for assertions

    def complete(self, *, system, messages, tools, max_tokens, timeout) -> ModelReply:
        self.calls.append({"system": system, "messages": list(messages), "tools": tools})
        if self.script is not None:
            item = self.script.pop(0)
            reply = item(messages) if callable(item) else item
            reply.provider = reply.provider or self.name
            return reply
        last = messages[-1]
        if last["role"] == "tool":
            data = json.loads(last["content"])
            results = data.get("results") or []
            if results:
                return ModelReply(
                    text=f"Try [[{results[0]['id']}]]; it looks like a good match.",
                    provider=self.name)
            return ModelReply(text="I couldn't find a matching place on Khojlo.",
                              provider=self.name)
        return ModelReply(
            tool_calls=[ToolCall(id="c1", name="search_businesses",
                                 arguments={"query": last["content"]})],
            provider=self.name)
