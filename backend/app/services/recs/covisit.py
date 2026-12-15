"""Co-visitation: "people who saved X also saved Y" (Module 10).

The simplest collaborative filtering. For every user, each business they engaged with gets
a strength (a save counts more than a view). Two businesses are similar when the same
people engaged with both: similarity = Σ min(strength) / √(total_a · total_b), a cosine
over the people who touched them. Computed in Python from the database and cached for
10 minutes (one API process, as for the chat registry; no Redis).
"""
from __future__ import annotations

import math
import threading
import time
from collections import defaultdict
from collections.abc import Mapping
from datetime import datetime, timedelta

from sqlalchemy import literal_column, select, union_all
from sqlalchemy.orm import Session

from app.models.activity import EventKind, UserEvent
from app.models.chat import Conversation
from app.models.engagement import BusinessView, SavedBusiness, SavedList
from app.models.review import Review

STRENGTH = {"save": 3.0, "review_good": 3.0, "chat": 2.0, "call": 2.0, "directions": 2.0,
            "share": 2.0, "dwell": 1.0, "view": 0.5}
MAX_STRENGTH = 3.0
LOOKBACK = timedelta(days=90)
TTL_SECONDS = 600

Similarity = dict[int, dict[int, float]]

_lock = threading.Lock()
_cache: tuple[float, Similarity] | None = None


def similarity(interactions: Mapping[int, Mapping[int, float]]) -> Similarity:
    """`interactions`: user → business → strength. Returns business → business → 0..1."""
    pair: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    total: dict[int, float] = defaultdict(float)
    for items in interactions.values():
        weights = {b: min(MAX_STRENGTH, w) for b, w in items.items() if w > 0}
        for b, w in weights.items():
            total[b] += w
        if len(weights) < 2:
            continue
        ids = sorted(weights)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                shared = min(weights[a], weights[b])
                pair[a][b] += shared
                pair[b][a] += shared
    return {
        a: {b: shared / math.sqrt(total[a] * total[b]) for b, shared in row.items()}
        for a, row in pair.items()
    }


def load_interactions(db: Session, now: datetime) -> dict[int, dict[int, float]]:
    since = now - LOOKBACK
    out: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))

    def rows(kind: str, user_id, business_id):
        return select(literal_column(f"'{kind}'"), user_id, business_id)

    events = [rows(kind.value, UserEvent.user_id, UserEvent.business_id).where(
        UserEvent.kind == kind, UserEvent.created_at >= since)
        for kind in (EventKind.call, EventKind.directions, EventKind.share)]
    # One query: the database is remote, so each one costs a network round trip.
    for kind, user_id, business_id in db.execute(union_all(
        rows("save", SavedList.user_id, SavedBusiness.business_id)
        .join(SavedList, SavedList.id == SavedBusiness.list_id),
        rows("review_good", Review.user_id, Review.business_id).where(Review.rating >= 4),
        rows("chat", Conversation.customer_id, Conversation.business_id),
        rows("view", BusinessView.viewer_id, BusinessView.business_id).where(
            BusinessView.created_at >= since, BusinessView.viewer_id.is_not(None)),
        *events,
        rows("dwell", UserEvent.user_id, UserEvent.business_id).where(
            UserEvent.kind == EventKind.dwell, UserEvent.value >= 15,
            UserEvent.created_at >= since),
    )):
        if user_id is not None and business_id is not None:
            out[user_id][business_id] += STRENGTH[kind]
    return out


def cached_similarity(db: Session, now: datetime) -> Similarity:
    global _cache
    with _lock:
        if _cache is not None and _cache[0] > time.monotonic():
            return _cache[1]
    table = similarity(load_interactions(db, now))
    with _lock:
        _cache = (time.monotonic() + TTL_SECONDS, table)
    return table


def clear_cache() -> None:
    global _cache
    with _lock:
        _cache = None
