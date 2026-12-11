"""Module 5 — rating recalculation, ranking score and review presentation."""
from __future__ import annotations

import math
from collections.abc import Iterable
from datetime import datetime, timedelta

from sqlalchemy import Select, and_, case, exists, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.business import BusinessProfile
from app.models.review import Review, ReviewPhoto
from app.models.user import User
from app.schemas.review import (
    OwnerReply,
    ReviewAuthor,
    ReviewedBusiness,
    ReviewOut,
    ReviewSort,
    ReviewSummary,
)
from app.services.business_service import photo_out

# The rating everyone sees (Module 8, FR-36): each review counts by how much its writer has
# shown they can be trusted, and until a business has this much trusted reviewing behind it,
# its category's average fills the gap. A few fake reviews hardly move it.
TRUST_NEEDED = 10.0

# Ranking also pulls the rating towards PRIOR_MEAN as if it had PRIOR_WEIGHT extra reviews,
# so one 5★ review doesn't outrank 4.8★ from 200.
PRIOR_MEAN = 3.5
PRIOR_WEIGHT = 3
VISITED = 1.5  # a review by someone who checked in at the shop counts this much more (FR-35)
MIN_CATEGORY_REVIEWS = 5  # fewer than this in the category: all of Khojlo's average instead


def active_reviews() -> Select:
    """Reviews that count: not deleted and not hidden by a moderator."""
    return select(Review).where(Review.deleted_at.is_(None), Review.is_approved.is_(True))


def _active(business_id: int):
    return and_(
        Review.business_id == business_id,
        Review.deleted_at.is_(None),
        Review.is_approved.is_(True),
    )


def weighted_rating(reviews: Iterable[tuple[int, float]], category_average: float) -> float:
    """The rating from (stars, writer's trust) pairs.

    (Σ trust × stars + gap × category average) ÷ (Σ trust + gap), where the gap is what's
    missing up to TRUST_NEEDED. From there on it's the plain trust-weighted average.
    """
    reviews = list(reviews)
    trusted = sum(t for _, t in reviews)
    gap = max(0.0, TRUST_NEEDED - trusted)
    return (sum(s * t for s, t in reviews) + gap * category_average) / (trusted + gap)


def category_average(db: Session, business: BusinessProfile) -> float:
    """The plain average of the other businesses in the category. Plain, so that one
    business's rating never depends on another's weighted one."""
    others = select(func.avg(Review.rating), func.count(Review.id)).join(
        BusinessProfile, BusinessProfile.id == Review.business_id).where(
        Review.deleted_at.is_(None), Review.is_approved.is_(True),
        BusinessProfile.id != business.id)
    for query in (others.where(BusinessProfile.category_id == business.category_id), others):
        average, count = db.execute(query).one()
        if count >= MIN_CATEGORY_REVIEWS:
            return float(average)
    return PRIOR_MEAN


def refresh_rating(db: Session, business: BusinessProfile, *, now: datetime | None = None
                   ) -> None:
    """SDD Algorithm 7: recalculate the rating and update the business."""
    from app.services.trust_service import account_trust  # avoids an import cycle

    db.flush()
    rows = db.execute(select(Review.rating, Review.user_id, Review.visited)
                      .where(_active(business.id))).all()
    business.review_count = len(rows)
    if not rows:
        business.rating = 0.0
        return
    trust = account_trust(db, {user_id for _, user_id, _ in rows}, now)
    business.rating = round(weighted_rating(
        [(stars, trust.get(user_id, 0.0) * (VISITED if visited else 1.0))
         for stars, user_id, visited in rows],
        category_average(db, business)), 2)


def refresh_ratings_by(db: Session, user: User, *, now: datetime | None = None) -> None:
    """After an account's standing changes, the ratings of what it reviewed change too."""
    for b in db.scalars(select(BusinessProfile).where(BusinessProfile.id.in_(
            select(Review.business_id).where(Review.user_id == user.id,
                                             Review.deleted_at.is_(None))))):
        refresh_rating(db, b, now=now)


def ranking_score(rating: float | None, count: int | None) -> float:
    """Sort key for "best rated": count-weighted, and unrated businesses last."""
    n = count or 0
    if n <= 0:
        return -1.0
    return (PRIOR_WEIGHT * PRIOR_MEAN + (rating or 0) * n) / (PRIOR_WEIGHT + n)


def needs_email(user: User) -> bool:
    """Whether they must verify their email before writing a review (BR-28)."""
    return (settings.REVIEW_NEEDS_VERIFIED_EMAIL and not user.is_verified
            and user.google_id is None)


def must_wait(db: Session, user: User, *, now: datetime | None = None) -> str | None:
    """Why this account can't write a review yet, or None (BR-28). A verified
    email, a few hours' wait and a daily limit make it slow to post fakes from many new
    accounts."""
    from app.services.moderation_service import aware, now_utc  # avoids an import cycle

    if needs_email(user):
        return "Please verify your email before you write a review."
    now = now or now_utc()
    hours = settings.REVIEW_MIN_ACCOUNT_HOURS
    age = now - (aware(user.created_at) or now)
    if hours and age < timedelta(hours=hours):
        left = max(1, math.ceil((timedelta(hours=hours) - age) / timedelta(hours=1)))
        return (f"New accounts can write reviews after {hours} hours. "
                f"Please come back in about {left} hour{'s' if left != 1 else ''}.")
    limit = settings.REVIEW_DAILY_LIMIT
    # Deleted ones count too, so deleting doesn't make room for more.
    if limit and (db.scalar(select(func.count(Review.id)).where(
            Review.user_id == user.id, Review.created_at > now - timedelta(days=1))) or 0) >= limit:
        return (f"You can write up to {limit} review{'s' if limit != 1 else ''} a day. "
                "Please come back tomorrow.")
    return None


def summary(db: Session, business_id: int, *, for_owner: bool = False) -> ReviewSummary:
    rows = db.execute(
        select(Review.rating, func.count(Review.id),
               func.sum(case((Review.visited.is_(True), 1), else_=0)))
        .where(_active(business_id)).group_by(Review.rating)
    ).all()
    distribution = {stars: 0 for stars in range(1, 6)}
    for stars, n, _ in rows:
        distribution[stars] = n
    count = sum(distribution.values())
    average = sum(s * n for s, n in distribution.items()) / count if count else 0.0
    with_photos = db.scalar(
        select(func.count(Review.id)).where(
            _active(business_id), exists().where(ReviewPhoto.review_id == Review.id)
        )
    )
    unreplied = None
    if for_owner:
        unreplied = db.scalar(
            select(func.count(Review.id)).where(_active(business_id), Review.owner_reply.is_(None))
        )
    rating = db.scalar(select(BusinessProfile.rating).where(BusinessProfile.id == business_id))
    return ReviewSummary(
        average=(rating or 0.0) if count else 0.0,
        plain_average=round(average, 2),
        count=count,
        distribution=distribution,
        with_photos=with_photos or 0,
        visited=sum(v or 0 for _, _, v in rows),
        unreplied=unreplied,
    )


def order_by(sort: ReviewSort) -> list:
    has_photos = exists().where(ReviewPhoto.review_id == Review.id)
    has_content = case((Review.comment != "", 1), (has_photos, 1), else_=0)
    newest = [Review.created_at.desc(), Review.id.desc()]
    return {
        ReviewSort.relevant: [
            User.is_verified.desc(), has_content.desc(), Review.helpful_count.desc(), *newest
        ],
        ReviewSort.recent: newest,
        ReviewSort.highest: [Review.rating.desc(), *newest],
        ReviewSort.lowest: [Review.rating.asc(), *newest],
        ReviewSort.helpful: [Review.helpful_count.desc(), *newest],
    }[sort]


def display_name(full_name: str) -> str:
    """ "Hassan Raza" → "Hassan R." (privacy, as in the SDD mockup)."""
    parts = [p for p in full_name.split() if p]
    if not parts:
        return "Khojlo user"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0].upper()}."


def author_out(user: User) -> ReviewAuthor:
    return ReviewAuthor(
        id=user.id,
        name=display_name(user.full_name),
        initials=user.initials,
        tone=user.avatar_tone,
        avatar=photo_out(user.avatar),
        is_verified=bool(user.is_verified),
    )


def to_out(
    review: Review,
    *,
    viewer_id: int | None = None,
    voted: set[int] = frozenset(),
    reported: set[int] = frozenset(),
) -> ReviewOut:
    reply = None
    # A held reply (BR-26) shows only to the owner who wrote it.
    held = review.reply_held_at is not None
    if review.owner_reply and (not held or review.business.owner_id == viewer_id):
        reply = OwnerReply(text=review.owner_reply, created_at=review.owner_reply_at,
                           under_review=held)
    return ReviewOut(
        id=review.id,
        business_id=review.business_id,
        rating=review.rating,
        comment=review.comment,
        photos=[photo_out(p.media) for p in review.photos],
        author=author_out(review.author),
        created_at=review.created_at,
        updated_at=review.updated_at,
        visited=review.visited,
        helpful_count=review.helpful_count,
        owner_reply=reply,
        is_mine=viewer_id is not None and review.user_id == viewer_id,
        voted_helpful=review.id in voted,
        reported=review.id in reported,
        is_visible=review.is_approved,
        under_review=review.held_at is not None,
    )


def reviewed_business(b: BusinessProfile) -> ReviewedBusiness:
    return ReviewedBusiness(
        id=b.id, name=b.name, tone=b.tone, cover=photo_out(b.cover),
        category_label=b.category_label,
    )
