"""The short "why you're seeing this" line on each card (Module 10).

Templates, not an LLM: the reason comes from the feature that added the most to the score.
Sending a user's saves or interests to an AI provider would break SEC-10, and one model call
per card would make Home slow.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from app.core.config import settings
from app.services.business_service import is_new_business
from app.services.recs import daypart
from app.services.recs.profile import TasteProfile, as_utc
from app.services.recs.scorer import FRESH_FULL_DAYS, Scored

VERBS = {"save": "saved", "review_good": "liked", "visit": "visited", "chat": "messaged", "call": "called",
         "directions": "visited", "share": "shared", "dwell": "checked out",
         "view": "checked out"}
EXPLORE = "Something different to try"

# Features that can name a reason, in the order to try when they tie.
_ORDER = ["similar", "match", "fresh", "trending", "near", "now", "time", "quality", "small"]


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
    if feature == "time":
        return daypart.part_of_day(now)[1]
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


# ───────────── "Why am I seeing this?" (M4): every part of the score, in words ─────────────
LABELS = {
    "match": "Your taste", "similar": "Like places you engaged with", "fresh": "New on Khojlo",
    "near": "Distance", "quality": "Rating", "trending": "Trending", "small": "Small business",
    "now": "Open now or an offer", "time": "Time of day", "fatigue": "Shown to you often",
    "fewer": "You asked for fewer",
}


def _detail(feature: str, s: Scored, profile: TasteProfile, names: Mapping[int, str],
            now: datetime, trust: float) -> str:
    b = s.business
    category = b.category.name.lower() if b.category else "this kind of place"
    f = s.features.get(feature, 0.0)
    if feature == "match":
        if b.category and profile.category.get(b.category.slug, 0) > 0:
            source = ("from your interests and activity"
                      if b.category.slug in profile.interests else "from your activity")
            return f"You like {category} ({source})"
        return "Not one of your usual kinds of place"
    if feature == "similar":
        if s.anchor is not None and s.anchor in names:
            return f"People who liked {names[s.anchor]} also liked it"
        return "Nothing you engaged with is close to it yet"
    if feature == "fresh":
        created = as_utc(b.created_at)
        days = max(0, (now - created).days) if created is not None else 0
        if created is None or days >= settings.NEW_BUSINESS_DAYS:
            return f"Joined Khojlo more than {settings.NEW_BUSINESS_DAYS} days ago"
        if not is_new_business(b, now):
            return ("A new branch, not a new business" if b.is_branch
                    else "It isn't a new business")
        text = ("Joined Khojlo today" if days == 0
                else f"Joined Khojlo {days} day{'s' if days != 1 else ''} ago")
        return text + (" · the new boost waits for the Verified badge" if trust < 1 else "")
    if feature == "near":
        return f"{s.distance_km:.1f} km away" if s.distance_km is not None \
            else "Your location wasn't shared, so it counts as average"
    if feature == "quality":
        if not b.review_count:
            return "No reviews yet"
        return f"{b.rating:.1f}★ from {b.review_count} review{'s' if b.review_count != 1 else ''}"
    if feature == "trending":
        return f"Busier this week than {round(f * 100)}% of places" if f else \
            "Quiet this week"
    if feature == "small":
        return "Fewer visits so far than most places" if f >= 0.5 else "One of the better-known places"
    if feature == "now":
        open_now, offer = f >= 0.6, f in (0.4, 1.0)
        if open_now and offer:
            return "Open now, with an offer on today"
        return "Open now" if open_now else "Offer on today" if offer else "Closed now, no offer"
    if feature == "time":
        label = daypart.part_of_day(now)[1]
        return label if f else "Not a usual pick at this time of day"
    if feature == "fatigue":
        return "Shown 3 or more times this week and not opened"
    if feature == "fewer":
        return f"You chose “Show fewer {category}”"
    return ""


def breakdown(s: Scored, profile: TasteProfile, names: Mapping[int, str], now: datetime,
              trust: float = 1.0) -> list[tuple[str, str, str, float]]:
    """(feature, label, detail, points out of 100): what added most first, minuses last."""
    rows = [(k, LABELS.get(k, k), _detail(k, s, profile, names, now, trust), round(v * 100, 1))
            for k, v in s.contributions.items()]
    # Pluses (biggest first), then the parts that added nothing, then the minuses.
    return sorted(rows, key=lambda r: (0 if r[3] > 0 else 1 if r[3] == 0 else 2, -abs(r[3])))
