"""Live events to the app over WebSockets (Module 9: new messages, "Seen", typing).

Each signed-in app keeps one socket open while it's in the foreground and closes it in the
background, so "has an open socket" doubles as "is looking at the app": messages to users
without one are pushed through Firebase instead (SRS PER-6, REL-5).

The registry lives in this process, so the API must run as a single worker. Several
workers would need a shared channel (e.g. PostgreSQL LISTEN/NOTIFY) between them.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

log = logging.getLogger("uvicorn.error")


# Close codes the app understands (4000-4999 are free for applications).
CLOSE_UNAUTHORIZED = 4401  # no valid access token: refresh it and try again
CLOSE_BLOCKED = 4403  # the account was just suspended or banned: don't reconnect


class ConnectionManager:
    def __init__(self) -> None:
        self._sockets: dict[int, set[WebSocket]] = defaultdict(set)

    def add(self, user_id: int, socket: WebSocket) -> None:
        self._sockets[user_id].add(socket)

    def remove(self, user_id: int, socket: WebSocket) -> None:
        sockets = self._sockets.get(user_id)
        if sockets is None:
            return
        sockets.discard(socket)
        if not sockets:
            del self._sockets[user_id]

    def is_online(self, user_id: int) -> bool:
        return bool(self._sockets.get(user_id))

    async def send(self, user_id: int, event: dict[str, Any]) -> None:
        for socket in list(self._sockets.get(user_id, ())):
            try:
                await socket.send_json(event)
            except Exception:  # closed without a clean disconnect
                self.remove(user_id, socket)

    async def disconnect(self, user_id: int, code: int) -> None:
        """Close every socket this user has open (e.g. their account was just deleted)."""
        for socket in list(self._sockets.pop(user_id, ())):
            try:
                await socket.close(code=code)
            except Exception:  # already closed
                pass

    async def block(self, user_id: int, message: str) -> None:
        """Tell an account it was just suspended or banned, then close its sockets."""
        await self.send(user_id, {"type": "account.blocked", "message": message})
        await self.disconnect(user_id, CLOSE_BLOCKED)

    async def publish(self, events: dict[int, dict[str, Any]]) -> None:
        """Send each user their own event (e.g. `is_mine` differs per participant)."""
        for user_id, event in events.items():
            await self.send(user_id, event)


manager = ConnectionManager()
