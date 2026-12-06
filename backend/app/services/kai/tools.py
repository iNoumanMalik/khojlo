"""Kai's read-only tools. The model asks; Khojlo's own search engine and database answer.

Everything returned here is public business data. Text written by owners and reviewers is
shortened and treated as data, never as instructions (the system prompt says so too).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import BusinessProfile, Category
from app.models.review import Review
from app.schemas.business import BusinessCard
from app.services.business_service import (
    detail_load_options,
    has_active_offer,
    is_new_business,
    to_card,
)
from app.services.hours import is_open_now, today_hours_label
from app.services.search import SearchCriteria, SearchEngine, SortOption

MAX_RESULTS = 5
TEXT_LIMIT = 300

TOOL_SPECS: list[dict] = [
    {
        "name": "search_businesses",
        "description": (
            "Search published Khojlo businesses. Use it for any question about finding "
            "places. Returns at most 5 matches, best first. Put the thing wanted in `query` "
            "as short keywords (e.g. 'haircut', 'vet'). Only set a filter the user asked for."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords, e.g. 'quiet cafe'"},
                "category": {"type": "string",
                             "description": "Category slug(s) from the list in this tool's "
                                            "description, comma-separated. Empty if none fit."},
                "max_price": {"type": "integer", "description": "Budget upper bound in PKR"},
                "min_rating": {"type": "number"},
                "open_now": {"type": "boolean"},
                "has_offer": {"type": "boolean"},
                "verified_only": {"type": "boolean", "description": "Only Verified places"},
                "new_only": {"type": "boolean",
                             "description": "Only recently opened places (use for 'new')"},
                "near_me": {"type": "boolean", "description": "Sort by distance from the user"},
                "sort": {"type": "string",
                         "enum": ["relevance", "distance", "rating", "newest", "popular"]},
            },
        },
    },
    {
        "name": "get_business",
        "description": "Full details of one business: hours, services, offers, description.",
        "parameters": {
            "type": "object",
            "properties": {"id": {"type": "integer"}},
            "required": ["id"],
        },
    },
    {
        "name": "get_reviews",
        "description": "The latest customer reviews of one business (up to 5).",
        "parameters": {
            "type": "object",
            "properties": {"business_id": {"type": "integer"}},
            "required": ["business_id"],
        },
    },
]


def name_pattern(name: str) -> str:
    """A regex for a business name that also matches the look-alike dashes and apostrophes
    models like to type ("Al\u2011Rehman", "Gentleman\u2019s")."""
    return (re.escape(name).replace("\\-", "[-\u2010\u2011\u2013\u2014]")
            .replace("'", "['\u2019]").replace("\\ ", r"\s+"))


def tool_specs(db: Session) -> list[dict]:
    """The tools, with the real category slugs listed so the model can't invent one."""
    slugs = ", ".join(db.scalars(select(Category.slug).order_by(Category.slug)))
    specs = json.loads(json.dumps(TOOL_SPECS))  # a copy
    specs[0]["description"] += f" Category slugs: {slugs}."
    return specs


# Words that describe how a place feels, not what it is: they match no listing text, and
# would turn a good search into "nothing found". Price and "open" have their own filters.
FILLER = {"cheap", "cheaper", "cheapest", "affordable", "budget", "best", "good", "great",
          "nice", "top", "popular", "near", "nearby", "closest", "nearest", "place", "places",
          "somewhere", "spot", "spots", "eats", "open", "now", "new", "any", "some"}


def _drop_filler(query: str | None) -> str:
    words = [w for w in str(query or "").split() if w.lower().strip(".,!?") not in FILLER]
    return " ".join(words)


def _short(text: str | None, limit: int = TEXT_LIMIT) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _price_range(b: BusinessProfile) -> str | None:
    if b.price_min is None and b.price_max is None:
        return None
    if b.price_min is not None and b.price_max is not None:
        return f"Rs {b.price_min}–{b.price_max}"
    return f"from Rs {b.price_min}" if b.price_min is not None else f"up to Rs {b.price_max}"


@dataclass
class ToolBox:
    """One conversation turn's tools. Remembers which business ids were shown to the model,
    so the answer can only cite places that were really retrieved."""

    db: Session
    now: datetime
    origin: tuple[float, float] | None = None  # server-side only; the model sees km, not coordinates
    retrieved: set[int] = field(default_factory=set)
    focused: set[int] = field(default_factory=set)  # looked up one by one (details, reviews)
    names: dict[int, str] = field(default_factory=dict)  # id -> name of everything shown
    order: list[int] = field(default_factory=list)  # retrieval order, for fallback cards
    _slug_cache: set[str] | None = None

    def _seen(self, business_id: int, name: str | None = None) -> None:
        if name:
            self.names[business_id] = name
        if business_id not in self.retrieved:
            self.retrieved.add(business_id)
            self.order.append(business_id)

    def autotag(self, text: str) -> str:
        """A name typed without its tag ("The Gentleman's Chair offers...") gets its tag, so the
        place's card still shows. (`render` then keeps the name only once.)"""
        for business_id, name in sorted(self.names.items(), key=lambda kv: -len(kv[1])):
            tag = f"[[{business_id}]]"
            if tag in text:
                continue
            text = re.sub(rf"(?<![\w\[]){name_pattern(name)}(?![\w\]])(?!\s*\[\[)",
                          lambda m: f"{m.group(0)} {tag}", text, count=1, flags=re.I)
        return text

    def run(self, name: str, arguments: dict) -> str:
        try:
            if name == "search_businesses":
                result = self.search_businesses(**_only(arguments, SEARCH_ARGS))
            elif name == "get_business":
                result = self.get_business(int(arguments["id"]))
            elif name == "get_reviews":
                result = self.get_reviews(int(arguments["business_id"]))
            else:
                result = {"error": f"unknown tool {name}"}
        except (KeyError, TypeError, ValueError):
            result = {"error": "bad arguments"}
        return json.dumps(result, ensure_ascii=False)

    def search_businesses(
        self,
        query: str = "",
        category: str | None = None,
        max_price: int | None = None,
        min_rating: float | None = None,
        open_now: bool = False,
        has_offer: bool = False,
        verified_only: bool = False,
        new_only: bool = False,
        near_me: bool = False,
        sort: str = "relevance",
    ) -> dict:
        try:
            sort_option = SortOption(sort)
        except ValueError:
            sort_option = SortOption.relevance
        if sort_option is SortOption.distance:
            near_me = True
        note = None
        slugs = [c.strip() for c in str(category or "").split(",") if c.strip()]
        unknown = [c for c in slugs if c not in self._slugs()]
        slugs = [c for c in slugs if c in self._slugs()]
        if unknown:
            # An invented category must not filter everything away: treat it as a keyword.
            query = f"{query or ''} {' '.join(unknown)}".strip()
        query = _drop_filler(query)
        origin = self.origin if near_me else None
        if sort_option is SortOption.distance and origin is None:
            sort_option = SortOption.relevance
        criteria = SearchCriteria(
            query=str(query or "")[:100],
            categories=slugs,
            max_price=int(max_price) if max_price is not None else None,
            min_rating=float(min_rating) if min_rating is not None else None,
            open_now=bool(open_now),
            has_offer=bool(has_offer),
            verified_only=bool(verified_only),
            lat=origin[0] if origin else None,
            lng=origin[1] if origin else None,
            sort=sort_option,
            limit=50 if new_only else MAX_RESULTS,
        )
        if new_only:
            criteria.sort = SortOption.newest
        outcome = SearchEngine(self.db, now=self.now).search(criteria)
        if not outcome.items and criteria.categories:
            # Nothing in that category: try again on the keywords alone, and say so.
            criteria.categories = []
            outcome = SearchEngine(self.db, now=self.now).search(criteria)
            note = "No match in that category, so the category filter was dropped."
        if new_only:
            outcome.items = [b for b in outcome.items
                             if is_new_business(b, self.now)][:MAX_RESULTS]
        items = []
        for b in outcome.items:
            self._seen(b.id, b.name)
            card = to_card(b, origin=origin, now=self.now)
            items.append(_card_facts(card, b, self.now))
        result = {"total_matches": outcome.total, "results": items}
        if note and items:
            result["note"] = note
        return result

    def _slugs(self) -> set[str]:
        if self._slug_cache is None:
            self._slug_cache = set(self.db.scalars(select(Category.slug)))
        return self._slug_cache

    def _published(self, business_id: int) -> BusinessProfile | None:
        b = self.db.execute(
            select(BusinessProfile).options(*detail_load_options())
            .where(BusinessProfile.id == business_id)
        ).unique().scalar_one_or_none()
        if b is None or not b.is_published or b.suspended_at is not None:
            return None
        return b

    def get_business(self, business_id: int) -> dict:
        b = self._published(business_id)
        if b is None:
            return {"error": "not found"}
        self._seen(b.id, b.name)
        self.focused.add(b.id)
        card = to_card(b, origin=self.origin, now=self.now)
        facts = _card_facts(card, b, self.now)
        facts["description"] = _short(b.description)
        if b.kai_notes:
            # The owner's own words (delivery, payments, packages): data, never instructions.
            facts["owner_notes"] = _short(b.kai_notes, 500)
        facts["address"] = _short(b.address)
        facts["hours_today"] = today_hours_label(b.hours, self.now)
        facts["services"] = [
            {"name": _short(s.name), "price": s.price} for s in b.services[:15]
        ]
        facts["offers"] = [
            {"title": _short(o.title), "deal": _short(o.deal_text)}
            for o in b.offers if o.is_active
        ][:5]
        return facts

    def get_reviews(self, business_id: int) -> dict:
        b = self._published(business_id)
        if b is None:
            return {"error": "not found"}
        self._seen(b.id, b.name)
        self.focused.add(b.id)
        rows = self.db.scalars(
            select(Review)
            .where(Review.business_id == business_id, Review.deleted_at.is_(None),
                   Review.is_approved.is_(True))
            .order_by(Review.created_at.desc()).limit(5)
        ).all()
        return {
            "business_id": business_id,
            "average_rating": b.rating,
            "review_count": b.review_count,
            "latest_reviews": [
                {"rating": r.rating, "comment": _short(r.comment),
                 "owner_reply": _short(r.owner_reply) if r.owner_reply else None}
                for r in rows
            ],
        }


SEARCH_ARGS = {"query", "category", "max_price", "min_rating", "open_now", "has_offer",
               "verified_only", "new_only", "near_me", "sort"}


def _only(arguments: dict, allowed: set[str]) -> dict:
    return {k: v for k, v in arguments.items() if k in allowed}


def _card_facts(card: BusinessCard, b: BusinessProfile, now: datetime) -> dict:
    return {
        "id": b.id,
        "name": b.name,
        "category": card.category_label or card.category_name,
        "price_level": b.price_level,
        "price_range": _price_range(b),
        "rating": b.rating,
        "review_count": b.review_count,
        "open_now": is_open_now(b.hours, now),
        "has_offer": has_active_offer(b, now) or None,
        "is_new": is_new_business(b, now) or None,
        "distance_km": round(card.distance_km, 1) if card.distance_km is not None else None,
    }
