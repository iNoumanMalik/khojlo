"""Who gets notified about what (SRS FR-21, UC-15, BR-14).

`notify()` checks each recipient's settings, adds the Notifications-list rows (in the
caller's transaction) and returns a `PushJob` for the endpoint to run as a background task
after committing, so sending never slows down the response.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from urllib.parse import quote

import anyio
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import session_scope
from app.models.business import BusinessProfile
from app.models.engagement import SavedBusiness, SavedList
from app.models.notification import DeviceToken, Notification, NotificationKind
from app.models.user import User
from app.schemas.notification import NotificationPrefs
from app.services import push
from app.services.realtime import manager

# Which setting (NotificationPrefs field) covers each kind.
PREF_FOR_KIND = {
    NotificationKind.message: "messages",
    NotificationKind.review: "reviews",
    NotificationKind.review_reply: "reviews",
    NotificationKind.offer: "offers",
    NotificationKind.new_business: "new_places",
    NotificationKind.trending: "trending",
}


def preferences(user: User) -> NotificationPrefs:
    stored = user.notification_prefs or {}
    return NotificationPrefs(**{k: v for k, v in stored.items() if k in NotificationPrefs.model_fields})


def wants(user: User, kind: NotificationKind) -> bool:
    """Kinds without a setting (Module 8's account and verification notices) always go."""
    pref = PREF_FOR_KIND.get(kind)
    return True if pref is None else getattr(preferences(user), pref)


def snippet(text: str, limit: int = 90) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def business_route(b: BusinessProfile) -> str:
    return f"/business/{b.id}"


def reviews_route(b: BusinessProfile) -> str:
    return f"/business/{b.id}/reviews?name={quote(b.name)}"


NOTICE_ROUTE = "/notices/{id}"


@dataclass
class PushJob:
    """Delivers a notification once the caller has committed.

    People with the app open (an open live socket, see `services/realtime.py`) get it
    live as `notification.new`, and the app shows it as a pop-up. Everyone else gets a
    push on their devices; tokens FCM says are dead are forgotten.

    Every push names its recipient (`data.user_id`), so a device that is signed in as
    someone else by now can tell the push isn't for the current account and drop it.
    """

    batches: list[tuple[list[str], push.PushMessage]]
    live: dict[int, dict[str, Any]] = field(default_factory=dict)

    def __call__(self) -> None:
        if self.live:
            _publish(self.live)
        dead: list[str] = []
        for tokens, message in self.batches:
            dead += push.get_sender().send(tokens, message).invalid
        if dead:
            with session_scope() as db:
                db.execute(delete(DeviceToken).where(DeviceToken.token.in_(dead)))
                db.commit()


def _on_loop(func: Callable[..., Awaitable[Any]], *args: Any) -> None:
    """Run a live-socket coroutine from a background task (a worker thread of the server's
    loop). Outside the server (e.g. a cron job) nobody is connected: nothing to do."""
    try:
        anyio.from_thread.run(func, *args)
    except RuntimeError:  # not in a worker thread of a running event loop
        pass


def _publish(events: dict[int, dict[str, Any]]) -> None:
    _on_loop(manager.publish, events)


def block_job(user_id: int, message: str) -> Callable[[], None]:
    """A background job: tell an account that's open right now that it was just suspended
    or banned, and close its live connection (the app signs out and says why)."""
    return lambda: _on_loop(manager.block, user_id, message)


def notify(
    db: Session,
    recipients: Iterable[User],
    kind: NotificationKind,
    title: str,
    body: str,
    route: str,
    *,
    tag: str | None = None,
    store: bool = True,
    details: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> PushJob | None:
    """Queue a notification for `recipients` who haven't turned this kind off.

    Chat messages (`kind=message`) are pushed only: the Chat tab is their list.
    With `details` (a moderation case), each row links to its own notice screen instead
    of `route`; the screen offers `route` as a button.
    The caller commits, then runs the returned job (if any) in the background.
    """
    users = {u.id: u for u in recipients if u is not None and wants(u, kind)}
    if not users:
        return None
    routes = {uid: route for uid in users}
    ids: dict[int, int] = {}
    if store and kind != NotificationKind.message:
        rows = [Notification(user_id=uid, kind=kind, title=title, body=body, route=route,
                             details=({"link": route, **details} if details else None),
                             **({"created_at": now} if now else {}))
                for uid in users]
        db.add_all(rows)
        db.flush()
        for row in rows:
            ids[row.user_id] = row.id
            if details:
                row.route = routes[row.user_id] = NOTICE_ROUTE.format(id=row.id)

    live = {uid: {"type": "notification.new",
                  "notification": {"id": ids.get(uid), "kind": kind.value, "title": title,
                                   "body": body, "route": routes[uid]}}
            for uid in users if kind != NotificationKind.message and manager.is_online(uid)}
    tokens: dict[int, list[str]] = {}
    for uid, token in db.execute(
            select(DeviceToken.user_id, DeviceToken.token).where(DeviceToken.user_id.in_(users))):
        if uid not in live:  # the app is open: the live pop-up is enough
            tokens.setdefault(uid, []).append(token)
    if not tokens and not live:
        return None
    return PushJob([
        (user_tokens, push.PushMessage(
            title=title, body=body, tag=tag,
            data={"route": routes[uid], "kind": kind.value, "user_id": str(uid)}))
        for uid, user_tokens in tokens.items()
    ], live)


# ─────────────── recipients for the Module 3 triggers ───────────────
def users_who_saved(db: Session, business: BusinessProfile) -> list[User]:
    """People who saved the business, except its owner (new-offer alerts)."""
    return list(db.scalars(
        # Not a join with DISTINCT: PostgreSQL can't compare the users' JSON columns.
        select(User).where(
            User.id != business.owner_id,
            User.id.in_(select(SavedList.user_id)
                        .join(SavedBusiness, SavedBusiness.list_id == SavedList.id)
                        .where(SavedBusiness.business_id == business.id)))
    ))


def users_interested_in(db: Session, business: BusinessProfile) -> list[User]:
    """People whose interests include the business's category, except its owner."""
    if business.category is None:
        return []
    slug = business.category.slug
    return [
        u for u in db.scalars(select(User).where(User.id != business.owner_id))
        if slug in (u.interests or [])
    ]
