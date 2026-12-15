"""Builds the personalised Home rows (Module 10, SRS FR-22, FR-11, BR-6).

    1. profile     the user's taste from stored signals (profile.py)
    2. score       every listed business, with named features (scorer.py)
    3. re-rank     variety, exploration slots, a business once per personal row
    4. rows        Featured find · For you · Because you saved X · New near you ·
                   Trending this week · Nearby · More for you (endless)

Trending and Nearby are statements about the data ("most viewed this week", "closest"), so
they aren't personalised or shuffled; they only drop places the user hid.
The same seed gives the same feed: the app sends a new one on pull-to-refresh.
"""
from __future__ import annotations

import random
import secrets
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import BusinessProfile, Category
from app.models.user import User
from app.services.business_service import card_load_options, is_new_business
from app.services.recs import covisit
from app.services.recs.profile import TasteProfile, load_profile
from app.services.recs.reasons import breakdown, new_label, reason
from app.services.recs.rerank import diversify, with_exploration
from app.services.recs.scorer import Context, Scored, load_context, score_all, trust_factor
from app.services.review_service import ranking_score

ROW_SIZE = 6
TRENDING_SIZE = 5
FEATURED_CHOICES = 3
MIN_ROW = 3  # a personal row with fewer places than this is left out
NEAR_KM = 15  # "New near you": within this distance
MORE_PAGE = 10
JITTER = 0.03  # small seeded noise, so close scores swap places on each refresh


@dataclass
class Row:
    key: str
    title: str
    layout: str  # hero | horizontal | list
    items: list[Scored]
    personal: bool = True  # shows reasons and counts towards "once per feed"


@dataclass
class PersonalFeed:
    rows: list[Row]
    more: list[Scored]  # the whole endless list; the first page is also a row
    profile: TasteProfile
    reasons: dict[int, str] = field(default_factory=dict)
    feed_id: str = ""
    businesses: list[BusinessProfile] = field(default_factory=list)
    categories: list[Category] = field(default_factory=list)

    @property
    def personalized(self) -> bool:
        return self.profile.personalized


def listed_businesses(db: Session) -> list[BusinessProfile]:
    return list(db.scalars(
        select(BusinessProfile).options(*card_load_options())
        .where(BusinessProfile.is_published.is_(True))
        .order_by(BusinessProfile.id)
    ))


def _featured(candidates: Sequence[Scored], rng: random.Random) -> Scored | None:
    pool = sorted(candidates, key=lambda s: -s.score)[:FEATURED_CHOICES]
    if not pool:
        return None
    return rng.choices(pool, weights=list(range(len(pool), 0, -1)))[0]


def _because_you_saved(ranked: Sequence[Scored], profile: TasteProfile, ctx: Context,
                       by_id: dict[int, BusinessProfile], used: set[int]
                       ) -> tuple[BusinessProfile, list[Scored], dict[int, str]] | None:
    """Places like the user's latest save: the same category first, then what the people
    who liked it also liked, each blended with the user's own score. A co-visited place
    must also be in the same group as a kind of place the user likes (Food & Drink,
    Shopping…): with little data (and in the seed, where reviewers spread over everything)
    co-visits alone are mostly noise, a gym after a café."""
    anchor = by_id.get(profile.latest_save) if profile.latest_save else None
    if anchor is None:
        return None
    neighbours = ctx.similar.get(anchor.id, {})
    top = max(neighbours.values(), default=0.0) or 1.0
    same = anchor.category.slug if anchor.category else None

    def closeness(s: Scored) -> float:
        return (1.0 if same and s.category == same else 0.0) \
            + 0.6 * neighbours.get(s.id, 0.0) / top + 0.5 * s.score

    group = {b.category.slug: b.category.group_name for b in by_id.values() if b.category}
    liked = {group.get(c) for c, v in profile.category.items() if v > 0} - {None, ""}
    pool = [s for s in ranked if s.id not in used
            and ((same and s.category == same)
                 or (neighbours.get(s.id, 0) > 0 and group.get(s.category) in liked))]
    picks = sorted(pool, key=lambda s: (-closeness(s), s.id))[:ROW_SIZE]
    if len(picks) < MIN_ROW:
        return None
    reasons = {s.id: (f"Similar to {anchor.name}" if same and s.category == same
                      else f"Liked by people who like {anchor.name}") for s in picks}
    return anchor, picks, reasons


def build(db: Session, user: User | None, *, now: datetime,
          origin: tuple[float, float] | None, seed: int | None,
          businesses: list[BusinessProfile] | None = None) -> PersonalFeed:
    businesses = businesses if businesses is not None else listed_businesses(db)
    by_id = {b.id: b for b in businesses}
    categories = list(db.scalars(select(Category)))
    profile = load_profile(db, user, now, by_id, categories)
    similar = covisit.cached_similarity(db, now) if profile.personalized else {}
    ctx = load_context(db, businesses, now, origin, similar)
    rng = random.Random(seed)

    scored = score_all(businesses, profile, ctx)
    for s in scored:  # in id order, so a seed always gives the same jitter
        s.score += rng.uniform(0, JITTER)
    visible = [s for s in scored if s.id not in profile.hidden]
    discover = sorted((s for s in visible if s.id not in profile.yours),
                      key=lambda s: -s.score)

    rows: list[Row] = []
    used: set[int] = set()

    def take(items: list[Scored]) -> list[Scored]:
        used.update(s.id for s in items)
        return items

    # The spotlight (Featured find, "New near you", exploration) is for verified, trusted
    # places (BR-25). The others still appear everywhere else on their merits.
    spotlight = [s for s in discover if s.spotlight]
    new = [s for s in spotlight if is_new_business(s.business, now)]
    hero = _featured(new or spotlight or discover, rng)
    if hero is not None:
        rows.append(Row("featured", "Featured find", "hero", take([hero])))

    # For you picks first: its best matches are the point of the feed. Diversity keeps it
    # to two of a category, so "Because you saved X" still finds places like X.
    ranked = with_exploration(diversify([s for s in discover if s.id not in used]),
                              profile, rng)
    for_you = ranked[:ROW_SIZE]
    rows.append(Row("for_you", "For you" if profile.personalized else "Worth exploring",
                    "horizontal", take(for_you)))
    row_reasons: dict[int, str] = {}
    saved = _because_you_saved(discover, profile, ctx, by_id, used)
    if saved is not None:
        anchor, picks, row_reasons = saved
        rows.append(Row("because_you_saved", f"Because you saved {anchor.name}", "horizontal",
                        take(picks)))


    unused_new = [s for s in new if s.id not in used]
    close = [s for s in unused_new if s.distance_km is not None and s.distance_km <= NEAR_KM]
    fresh = None
    if origin and len(close) >= MIN_ROW:
        fresh = Row("new_near_you", "New near you", "horizontal", diversify(close, ROW_SIZE))
    elif len(unused_new) >= MIN_ROW:
        fresh = Row("new_near_you", "New on Khojlo", "horizontal",
                    diversify(unused_new, ROW_SIZE))
    if fresh is not None:
        rows.append(fresh)
        take(fresh.items)
        row_reasons.update({s.id: new_label(s, now) for s in fresh.items if not s.explore})

    trending = sorted(
        (s for s in visible if s.features["trending"] > 0),
        key=lambda s: (-s.features["trending"],
                       -ranking_score(s.business.rating, s.business.review_count), s.id),
    )[:TRENDING_SIZE]
    if trending:
        rows.append(Row("trending", "Trending this week", "list", trending, personal=False))
    else:  # nothing viewed this week yet: the best rated instead
        best = sorted(visible, key=lambda s: (
            -ranking_score(s.business.rating, s.business.review_count), s.id))[:TRENDING_SIZE]
        rows.append(Row("trending", "Top rated", "list", best, personal=False))

    if origin:
        nearby = sorted((s for s in visible if s.distance_km is not None),
                        key=lambda s: (s.distance_km, s.id))[:ROW_SIZE]
        rows.append(Row("nearby", "Nearby", "horizontal", nearby, personal=False))

    # The endless list: everything else, ranked, with variety and exploration slots.
    more = with_exploration(diversify([s for s in discover if s.id not in used]),
                            profile, rng)
    if more:
        rows.append(Row("more_for_you", "More for you" if profile.personalized
                        else "More to explore", "list", more[:MORE_PAGE]))

    names = {b.id: b.name for b in businesses}
    reasons = {s.id: reason(s, profile, names, now)
               for row in rows if row.personal for s in row.items}
    reasons.update({s.id: reason(s, profile, names, now) for s in more})
    reasons.update(row_reasons)
    return PersonalFeed(rows=rows, more=more, profile=profile, reasons=reasons,
                        feed_id=secrets.token_hex(6), businesses=businesses,
                        categories=categories)


def impressions(feed: PersonalFeed) -> list[tuple[str, int, int]]:
    return [(row.key, i, s.id) for row in feed.rows for i, s in enumerate(row.items)]



@dataclass
class Explanation:
    scored: Scored
    reason: str
    personalized: bool
    factors: list[tuple[str, str, str, float]]


def explain(db: Session, user: User | None, business_id: int, *, now: datetime,
            origin: tuple[float, float] | None) -> Explanation | None:
    """"Why am I seeing this?" for one business: its score for this user, part by part.
    The same profile, context and weights as the feed, so the bars add up to its score
    (before the small refresh jitter and the variety re-rank)."""
    businesses = listed_businesses(db)
    by_id = {b.id: b for b in businesses}
    if business_id not in by_id:
        return None
    profile = load_profile(db, user, now, by_id, list(db.scalars(select(Category))))
    similar = covisit.cached_similarity(db, now) if profile.personalized else {}
    ctx = load_context(db, businesses, now, origin, similar)
    scored = next(s for s in score_all(businesses, profile, ctx) if s.id == business_id)
    names = {b.id: b.name for b in businesses}
    return Explanation(scored, reason(scored, profile, names, now), profile.personalized,
                       breakdown(scored, profile, names, now,
                                 trust_factor(scored.business, ctx)))
