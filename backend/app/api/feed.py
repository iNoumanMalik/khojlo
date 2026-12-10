import random
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user
from app.core import ttl_cache
from app.core.database import get_db
from app.models.business import BusinessProfile
from app.models.user import User
from app.api.promotions import feed_banners
from app.schemas.business import BusinessCard, CategoryOut
from app.schemas.feed import FeedResponse, FeedSection, WhyFactor, WhyResponse
from app.services import promotion_service as ps
from app.services.business_service import card_load_options, to_card
from app.services.hours import to_local
from app.services.recs import feed as recs
from app.services.recs.events import hidden_businesses, record_impressions_later

router = APIRouter(prefix="/feed", tags=["feed"])


NEW_THIS_WEEK = timedelta(days=7)


def _greeting(user: User | None, businesses, now: datetime) -> tuple[str, str]:
    """The greeting ("Good evening, Ali") and a headline from real data: how many businesses joined
    Khojlo in the last 7 days. The hour is the businesses' local time, not UTC."""
    hour = to_local(now).hour
    part = ("morning" if 5 <= hour < 12 else "afternoon" if 12 <= hour < 17
            else "evening" if 17 <= hour < 21 else "night")
    first = (user.full_name.split() or ["explorer"])[0] if user else "explorer"
    greeting = f"Good {part}, {first}" if part != "night" else f"Hello, {first}"

    week_ago = now - NEW_THIS_WEEK
    new = sum(1 for b in businesses
              if b.created_at and (b.created_at if b.created_at.tzinfo
                                   else b.created_at.replace(tzinfo=timezone.utc)) >= week_ago)
    if new == 1:
        headline = "1 hidden gem\nopened this week"
    elif new > 1:
        headline = f"{new} hidden gems\nopened this week"
    else:
        total = len(businesses)
        headline = (f"{total} local {'gem' if total == 1 else 'gems'}\nwaiting to be found"
                    if total else "Discover what’s\nnew nearby")
    return greeting, headline


def _cards(feed: recs.PersonalFeed, items: list, origin, *, reasons: bool) -> list[BusinessCard]:
    cards = []
    for s in items:
        card = to_card(s.business, origin=origin)
        if reasons:
            card.reason = feed.reasons.get(s.id)
        cards.append(card)
    return cards


@router.get("", response_model=FeedResponse)
def get_feed(
    background_tasks: BackgroundTasks,
    lat: float | None = Query(default=None),
    lng: float | None = Query(default=None),
    # The app sends a new seed on each pull-to-refresh, so the rotating rows change then
    # and stay put when the user just comes back to Home. Without one, every call varies.
    seed: int | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> FeedResponse:
    now = datetime.now(timezone.utc)
    # Scheduled offers and campaigns that have started owe their "it's live" notification.
    # There's no scheduler, so Home (the most visited screen) sends them; the
    # `app.jobs.promotions` job does the same from cron.
    jobs = ps.due_notices(db, now) if ttl_cache.due("due_notices") else []
    if jobs:
        db.commit()
        for job in jobs:
            background_tasks.add_task(job)

    origin = (lat, lng) if lat is not None and lng is not None else None
    feed = recs.build(db, user, now=now, origin=origin, seed=seed)

    # Home's chips: only categories with published businesses, so none leads nowhere.
    # Counted from what the feed already loaded, as are the campaigns below.
    counts = Counter(b.category_id for b in feed.businesses)
    categories = [CategoryOut.model_validate(c).model_copy(update={"business_count": counts[c.id]})
                  for c in sorted(feed.categories, key=lambda c: (c.sort_order, c.name))
                  if counts[c.id]]
    campaigns = [c for b in feed.businesses for c in b.campaigns]
    sections = [
        FeedSection(key=row.key, title=row.title, layout=row.layout,
                    businesses=_cards(feed, row.items, origin, reasons=row.personal))
        for row in feed.rows
    ]
    if user is not None and feed.personalized:
        background_tasks.add_task(record_impressions_later, user.id, feed.feed_id,
                                  recs.impressions(feed))

    greeting, headline = _greeting(user, feed.businesses, now)
    return FeedResponse(
        greeting=greeting,
        headline=headline,
        categories=categories,
        sections=sections,
        campaigns=feed_banners(campaigns, now, rng=random.Random(seed)),
        feed_id=feed.feed_id,
        personalized=feed.personalized,
        has_more=len(feed.more) > recs.MORE_PAGE,
    )


@router.get("/more", response_model=list[BusinessCard])
def more_for_you(
    page: int = Query(default=1, ge=1, le=100),
    lat: float | None = Query(default=None),
    lng: float | None = Query(default=None),
    seed: int | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> list[BusinessCard]:
    """The endless "More for you" list after its first page (which `/feed` includes).
    Send the same seed as the feed, so the pages continue the same ranking."""
    origin = (lat, lng) if lat is not None and lng is not None else None
    feed = recs.build(db, user, now=datetime.now(timezone.utc), origin=origin, seed=seed)
    start = page * recs.MORE_PAGE
    return _cards(feed, feed.more[start:start + recs.MORE_PAGE], origin, reasons=True)


@router.get("/why/{business_id}", response_model=WhyResponse)
def why(
    business_id: int,
    lat: float | None = Query(default=None),
    lng: float | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> WhyResponse:
    """Module 10 (FR-34): why this business is in the feed, as the parts of its score.
    Uses only what the feed already uses; nothing is sent anywhere else (SEC-10, SEC-11)."""
    origin = (lat, lng) if lat is not None and lng is not None else None
    found = recs.explain(db, user, business_id, now=datetime.now(timezone.utc), origin=origin)
    if found is None:
        raise HTTPException(status_code=404, detail="Business not found")
    factors = [WhyFactor(key=k, label=label, detail=detail, points=points)
               for k, label, detail, points in found.factors]
    return WhyResponse(business_id=business_id, reason=found.reason,
                       personalized=found.personalized,
                       score=round(sum(f.points for f in factors), 1), factors=factors)


@router.get("/surprise", response_model=list[dict])
def surprise(db: Session = Depends(get_db),
             user: User | None = Depends(get_optional_user)) -> list[dict]:
    """Shuffle stack for the "Surprise Me" screen: every listed business, in a new random
    order each time (suspended ones are unpublished, so they never appear; nor do places
    the user said they're not interested in)."""
    hidden = hidden_businesses(db, user.id) if user else set()
    businesses = [b for b in db.execute(
        select(BusinessProfile)
        .options(*card_load_options())
        .where(BusinessProfile.is_published.is_(True))
    ).scalars().all() if b.id not in hidden]
    random.shuffle(businesses)
    return [to_card(b).model_dump() for b in businesses]
