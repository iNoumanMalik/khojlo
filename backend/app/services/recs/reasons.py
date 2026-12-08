"""The short "why you're seeing this" line on each card (Module 10).

Templates, not an LLM: the reason comes from the feature that added the most to the score.
Sending a user's saves or interests to an AI provider would break SEC-10, and one model call
per card would make Home slow.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from app.services.recs.profile import TasteProfile, as_utc
from app.services.recs.scorer import FRESH_FULL_DAYS, Scored

VERBS = {"save": "saved", "review_good": "liked", "chat": "messaged", "call": "called",
         "directions": "visited", "share": "shared", "dwell": "checked out",
         "view": "checked out"}
EXPLORE = "Something different to try"

# Features that can name a reason, in the order to try when they tie.
_ORDER = ["similar", "match", "fresh", "trending", "near", "now", "quality", "small"]


def _km(s: Scored) -> str:
    return f"{s.distance_km:.1f} km" if s.distance_km is not None else ""


def _template(feature: str, s: Scored, profile: TasteProfile,
              names: Mapping[int, str], now: datetime) -> str | None:
    b = s.business
    if feature == "similar" and s.anchor is not None and s.anchor in names:
        verb = VERBS.get(profile.engaged.get(s.anchor, "view"), "checked out")
        return f"Because you {verb} {names[s.anchor]}"
    if feature == "match" and b.category is not None \
            and profile.category.get(b.category.slug, 0) > 0:
        return f"Because you like {b.category.name.lower()}"
    if feature == "fresh":
        return new_label(s, now)
    if feature == "trending":
        return "Trending this week"
    if feature == "near" and s.distance_km is not None:
        return f"Close to you · {_km(s)}"
    if feature == "now":
        open_now = s.features["now"] >= 0.6
        offer = s.features["now"] in (0.4, 1.0)
        if open_now and offer:
            return "Open now · offer on today"
        return "Open now" if open_now else "Offer on today"
    if feature == "quality" and b.review_count:
        people = "person" if b.review_count == 1 else "people"
        return f"Rated {b.rating:.1f}★ by {b.review_count} {people}"
    if feature == "small":
        return "A small local find"
    return None


def new_label(s: Scored, now: datetime) -> str:
    """ "New this week · 1.2 km" or "New on Khojlo"."""
    created = as_utc(s.business.created_at)
    week = created is not None and (now - created).days < FRESH_FULL_DAYS
    label = "New this week" if week else "New on Khojlo"
    return f"{label} · {_km(s)}" if _km(s) else label


def reason(s: Scored, profile: TasteProfile, names: Mapping[int, str], now: datetime) -> str:
    if s.explore:
        return EXPLORE
    ranked = sorted(
        (f for f in _ORDER if s.contributions.get(f, 0) > 0),
        key=lambda f: (-s.contributions[f], _ORDER.index(f)),
    )
    for feature in ranked:
        text = _template(feature, s, profile, names, now)
        if text:
            return text
    return "Picked for you"
