"""The weighted, explainable score (Module 10, SRS FR-22, BR-6).

    score = 0.38·match + 0.15·similar + 0.07·fresh·trust + 0.10·near + 0.10·quality
          + 0.06·trending + 0.05·small + 0.05·now + 0.04·time − fatigue − show-fewer penalty

Every feature is between 0 and 1, so each weight is the most that feature can add, and the
biggest contribution names the reason on the card. Weights are set by hand on purpose: we
have too little real activity to learn them, and hand-set weights can be defended one by one.

`fresh` was 0.15 in the plan. The offline eval (`python -m evals.recs.run`) showed that this
filled most of the top 10 with new places and found fewer held-out saves than the old
interests row. At 0.07 (the 0.08 moved to `match`) the scorer finds more than the old row and
new places still fill about 46% of the top 10, above the 30% target; exploration slots and
the cold-start shift keep new places visible even for users we know well.

`time` (M4) is how well the kind of place suits the hour (`daypart.py`: cafés in the morning,
restaurants at dinner), only while it is open. Its 0.04 came from `trending`, which the
ablation showed lowers nDCG.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import func, literal_column, select, union_all
from sqlalchemy.orm import Session

from app.core import ttl_cache
from app.core.config import settings
from app.models.business import BusinessProfile
from app.models.engagement import BusinessView, SavedBusiness
from app.services.business_service import (
    campaign_ref,
    has_active_offer,
    haversine_km,
    is_new_business,
)
from app.services.hours import is_open_now
from app.services.recs import daypart
from app.services.recs.covisit import Similarity
from app.services.recs.profile import TasteProfile, as_utc
from app.services.review_service import PRIOR_MEAN, ranking_score
from app.services.trust_service import business_trust, reach

WEIGHTS: dict[str, float] = {
    "match": 0.38,
    "similar": 0.15,
    "fresh": 0.07,
    "near": 0.10,
    "quality": 0.10,
    "trending": 0.06,
    "small": 0.05,
    "now": 0.05,
    "time": 0.04,
}
FRESH_FULL_DAYS = 7  # full "new" boost for the first week, then it fades to 0 at 30 days
NEAR_HALF_KM = 2.0  # near = 0.5 at 2 km
UNKNOWN_DISTANCE = 0.5
FATIGUE = 0.10
FATIGUE_IMPRESSIONS = 3
FEWER_PENALTY = 0.20
TRENDING_WINDOW = timedelta(days=7)


@dataclass
class Context:
    """What the score needs besides the user: where they are, when, and what's popular."""

    now: datetime
    origin: tuple[float, float] | None = None
    trending: dict[int, float] = field(default_factory=dict)  # percentile, 0..1
    small: dict[int, float] = field(default_factory=dict)  # 1 − all-time popularity percentile
    trust: dict[int, float] = field(default_factory=dict)  # Module 8's business trust
    similar: Similarity = field(default_factory=dict)


@dataclass
class Scored:
    business: BusinessProfile
    score: float
    features: dict[str, float]
    contributions: dict[str, float]
    distance_km: float | None = None
    # The business the user engaged with that makes this one "similar" (for the reason).
    anchor: int | None = None
    explore: bool = False
    spotlight: bool = True  # verified and trusted: may be shown as a new find (BR-25)

    @property
    def id(self) -> int:
        return self.business.id

    @property
    def category(self) -> str | None:
        return self.business.category.slug if self.business.category else None


def percentiles(values: Mapping[int, float], ids: Iterable[int]) -> dict[int, float]:
    """Each id's share of the others it beats (ties count half). Zero stays zero."""
    ids = list(ids)
    pool = sorted(values.get(i, 0.0) for i in ids)
    n = len(pool)
    out = {}
    for i in ids:
        v = values.get(i, 0.0)
        if v <= 0 or n == 0:
            out[i] = 0.0
            continue
        below = sum(1 for x in pool if x < v)
        equal = sum(1 for x in pool if x == v)
        out[i] = (below + 0.5 * equal) / n
    return out


def _recent_points(db: Session, since: datetime) -> dict[int, float]:
    """A point per view and three per save since then. One query, for a remote database."""
    points: dict[int, float] = {}
    for business_id, count, worth in db.execute(union_all(
        select(BusinessView.business_id, func.count(BusinessView.id), literal_column("1"))
        .where(BusinessView.created_at >= since).group_by(BusinessView.business_id),
        select(SavedBusiness.business_id, func.count(SavedBusiness.id), literal_column("3"))
        .where(SavedBusiness.created_at >= since).group_by(SavedBusiness.business_id),
    )):
        points[business_id] = points.get(business_id, 0.0) + float(worth * count)
    return points


def popularity(db: Session, businesses: list[BusinessProfile], now: datetime
               ) -> tuple[dict[int, float], dict[int, float]]:
    """(trending percentile over the last 7 days, small-business score)."""
    ids = [b.id for b in businesses]
    recent = ttl_cache.remember(("popularity", id(db.get_bind())),
                                lambda: _recent_points(db, now - TRENDING_WINDOW))
    all_time = {b.id: float((b.view_count or 0) + 3 * (b.save_count or 0)) for b in businesses}
    known = percentiles(all_time, ids)
    return percentiles(recent, ids), {i: 1.0 - known[i] for i in ids}


def load_context(db: Session, businesses: list[BusinessProfile], now: datetime,
                 origin: tuple[float, float] | None, similar: Similarity) -> Context:
    trending, small = popularity(db, businesses, now)
    # Remembered for a minute. A lost badge, a hold or a suspension still counts at once:
    # `reach` checks those on the business itself.
    ids = tuple(sorted(b.id for b in businesses))
    trust = ttl_cache.remember(("trust", id(db.get_bind()), ids),
                               lambda: business_trust(db, businesses, now))
    return Context(now=now, origin=origin, trending=trending, small=small,
                   trust=trust, similar=similar)


def trust_factor(b: BusinessProfile, ctx: Context) -> float:
    """1.0 if the listing may have the "new" boost and the spotlight, else 0.0.

    It needs the Verified badge and enough business trust (Module 8, BR-25); one report
    from a rival isn't enough to lose it. Whether a place is New at all is decided by
    `business_service.is_new_business` (opening date, branch), which `fresh` asks.
    """
    return 1.0 if reach(b, ctx.trust.get(b.id, 1.0)) else 0.0


def fresh(b: BusinessProfile, now: datetime) -> float:
    created = as_utc(b.created_at)
    if created is None or not is_new_business(b, now):
        return 0.0
    age = (now - created).total_seconds() / 86400
    if age <= FRESH_FULL_DAYS:
        return 1.0
    span = settings.NEW_BUSINESS_DAYS - FRESH_FULL_DAYS
    return max(0.0, 1.0 - (age - FRESH_FULL_DAYS) / span) if span > 0 else 0.0


def quality(b: BusinessProfile) -> float:
    rating = ranking_score(b.rating, b.review_count)
    base = (PRIOR_MEAN if rating < 0 else rating) / 5
    return min(1.0, base + (0.1 if b.is_verified else 0.0))


def weights_for(profile: TasteProfile) -> dict[str, float]:
    """Cold start: until we know the user (confidence < 1), the weight of `similar` (and of
    `match`, unless they picked interests) moves to new, nearby and trending places."""
    w = dict(WEIGHTS)
    unknown = 1.0 - profile.confidence
    moved = w["similar"] * unknown
    w["similar"] -= moved
    match_share = 0.5 if profile.interests else 1.0
    taken = w["match"] * unknown * match_share
    w["match"] -= taken
    moved += taken
    for key in ("fresh", "near", "trending"):
        w[key] += moved / 3
    return w


def score_all(businesses: Iterable[BusinessProfile], profile: TasteProfile,
              ctx: Context) -> list[Scored]:
    weights = weights_for(profile)
    businesses = list(businesses)
    top_category = max((v for v in profile.category.values() if v > 0), default=0.0)
    top_price = max(profile.price.values(), default=0.0)
    engaged = {b: profile.business.get(b, 0.0) for b in profile.engaged}

    raw_similar: dict[int, tuple[float, int | None]] = {}
    for b in businesses:
        best, anchor, total = 0.0, None, 0.0
        for e, points in engaged.items():
            if points <= 0 or e == b.id:
                continue
            term = ctx.similar.get(e, {}).get(b.id, 0.0) * points
            total += term
            if term > best:
                best, anchor = term, e
        raw_similar[b.id] = (total, anchor)
    top_similar = max((v for v, _ in raw_similar.values()), default=0.0)

    out = []
    for b in businesses:
        slug = b.category.slug if b.category else None
        cat = profile.category.get(slug, 0.0) if slug else 0.0
        match = max(0.0, cat) / top_category if top_category > 0 else 0.0
        if top_price > 0:
            match = 0.85 * match + 0.15 * profile.price.get(b.price_level, 0.0) / top_price
        similar, anchor = raw_similar[b.id]
        distance = None
        if ctx.origin and b.latitude is not None and b.longitude is not None:
            distance = haversine_km(ctx.origin[0], ctx.origin[1], b.latitude, b.longitude)
        open_now = is_open_now(b.hours, ctx.now)
        offer = has_active_offer(b, ctx.now) or campaign_ref(b, ctx.now) is not None
        features = {
            "match": match,
            "similar": similar / top_similar if top_similar > 0 else 0.0,
            "fresh": fresh(b, ctx.now) * trust_factor(b, ctx),
            "near": UNKNOWN_DISTANCE if distance is None else 1 / (1 + distance / NEAR_HALF_KM),
            "quality": quality(b),
            "trending": ctx.trending.get(b.id, 0.0),
            "small": ctx.small.get(b.id, 0.0),
            "now": (0.6 if open_now else 0.0) + (0.4 if offer else 0.0),
            # Hours unknown: half the fit; closed: none.
            "time": daypart.fit(slug, ctx.now) * (1.0 if open_now else
                                                  0.5 if open_now is None else 0.0),
        }
        contributions = {k: weights[k] * v for k, v in features.items()}
        score = sum(contributions.values())
        if profile.impressions.get(b.id, 0) >= FATIGUE_IMPRESSIONS \
                and b.id not in profile.touched_recently:
            score -= FATIGUE
            contributions["fatigue"] = -FATIGUE
        if cat < 0:
            penalty = FEWER_PENALTY * min(1.0, -cat / 4)
            score -= penalty
            contributions["fewer"] = -penalty
        out.append(Scored(b, score, features, contributions, distance,
                          anchor if features["similar"] > 0 else None,
                          spotlight=trust_factor(b, ctx) > 0))
    return out
