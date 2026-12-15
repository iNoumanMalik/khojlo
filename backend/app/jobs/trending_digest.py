"""Tell each user what's trending in their interests (Module 3: "trending listings").

    python -m app.jobs.trending_digest            # send
    python -m app.jobs.trending_digest --dry-run  # list who would get what, send nothing

Module 10 (M4): for a user with the personalised feed on, the pick is the trending place
(viewed or saved in the last 7 days) that the feed's own scorer ranks highest for them, among
kinds of place they like or places like ones they liked; never their own, hidden, already
saved, reviewed or messaged places. The body says why when it is a place they liked
("Because you saved …"). With the feed
switched off, it is as before: the published business in their interests with the most
profile views over the last 7 days (ties go to the better, count-weighted rating).

Nobody gets more than one within 20 hours, so it's safe to run again, e.g. from a daily cron
job after the demo.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import SessionLocal
from app.models.business import BusinessProfile
from app.models.engagement import BusinessView
from app.models.notification import Notification, NotificationKind
from app.models.user import User
from app.models.business import Category
from app.services import notification_service as ns
from app.services.recs import covisit
from app.services.recs.feed import listed_businesses
from app.services.recs.profile import load_profile
from app.services.recs.reasons import reason
from app.services.recs.scorer import Context, load_context, score_all, trust_factor
from app.services.review_service import ranking_score

WINDOW = timedelta(days=7)
QUIET_PERIOD = timedelta(hours=20)


# Already theirs in a stronger way than a view: no need to tell them it's trending.
KNOWN = {"save", "review_good", "review_bad", "visit", "chat"}


def _personal_pick(db: Session, user: User, ctx: Context, businesses: list[BusinessProfile],
                   categories: list[Category], now: datetime
                   ) -> tuple[BusinessProfile, str] | None:
    """The trending place the feed's scorer likes best for this user, and why."""
    by_id = {b.id: b for b in businesses}
    profile = load_profile(db, user, now, by_id, categories)
    trending = [b for b in businesses if ctx.trending.get(b.id, 0) > 0
                and trust_factor(b, ctx) > 0  # pushes are for trusted places (BR-25)
                and not profile.excluded(b.id) and profile.engaged.get(b.id) not in KNOWN]
    relevant = [s for s in score_all(trending, profile, ctx)
                if s.features["match"] > 0 or s.features["similar"] > 0]
    if not relevant:
        return None
    best = max(relevant, key=lambda s: (s.score, -s.id))
    return best.business, reason(best, profile, {b.id: b.name for b in businesses}, now)


def trending_picks(db: Session, now: datetime | None = None) -> list[tuple[User, BusinessProfile]]:
    return [(user, b) for user, b, _ in _picks(db, now)]


def _picks(db: Session, now: datetime | None = None
           ) -> list[tuple[User, BusinessProfile, str | None]]:
    now = now or datetime.now(timezone.utc)
    views = dict(db.execute(
        select(BusinessView.business_id, func.count(BusinessView.id))
        .where(BusinessView.created_at >= now - WINDOW)
        .group_by(BusinessView.business_id)
    ).all())
    businesses = db.scalars(
        select(BusinessProfile).options(selectinload(BusinessProfile.category))
        .where(BusinessProfile.is_published.is_(True), BusinessProfile.category_id.is_not(None))
    ).all()

    def heat(b: BusinessProfile) -> tuple[int, float]:
        return views.get(b.id, 0), ranking_score(b.rating, b.review_count)

    by_category: dict[str, list[BusinessProfile]] = {}
    for b in sorted(businesses, key=heat, reverse=True):
        by_category.setdefault(b.category.slug, []).append(b)

    recently_told = set(db.scalars(select(Notification.user_id).where(
        Notification.kind == NotificationKind.trending,
        Notification.created_at >= now - QUIET_PERIOD,
    )))
    listed = listed_businesses(db)
    ctx = load_context(db, listed, now, None, covisit.cached_similarity(db, now))
    categories = list(db.scalars(select(Category)))
    picks = []
    for user in db.scalars(select(User).order_by(User.id)):
        if user.id in recently_told or not ns.wants(user, NotificationKind.trending):
            continue
        if user.personalized_feed:
            found = _personal_pick(db, user, ctx, listed, categories, now)
            if found:
                picks.append((user, found[0], found[1]))
            continue
        if not user.interests:
            continue
        candidates = [
            b for slug in user.interests for b in by_category.get(slug, [])
            if b.owner_id != user.id and trust_factor(b, ctx) > 0
        ]
        if candidates:
            picks.append((user, max(candidates, key=heat), None))
    return picks


def run(db: Session, *, now: datetime | None = None, dry_run: bool = False
        ) -> list[tuple[User, BusinessProfile]]:
    now = now or datetime.now(timezone.utc)
    picks = _picks(db, now)
    jobs = []
    for user, b, why in picks:
        category = b.category_label or b.category.name
        body = f"{b.name} is popular this week"
        # "Because you saved X" adds something; "Because you like cafés" repeats the title.
        if why and why.startswith("Because you") and not why.startswith("Because you like"):
            body += f". {why}"
        elif b.tagline:
            body += f": {ns.snippet(b.tagline, 70)}"
        job = ns.notify(db, [user], NotificationKind.trending, title=f"Trending in {category}",
                        body=body, route=ns.business_route(b), now=now)
        if job is not None:
            jobs.append(job)
    picks = [(user, b) for user, b, _ in picks]
    if dry_run:
        db.rollback()
        return picks
    db.commit()
    for job in jobs:
        job()
    return picks


def main(argv: list[str]) -> None:
    dry_run = "--dry-run" in argv
    db = SessionLocal()
    try:
        picks = run(db, dry_run=dry_run)
        verb = "Would notify" if dry_run else "Notified"
        for user, b in picks:
            print(f"{verb} {user.email}: {b.name} ({b.category.name})")
        print(f"{verb} {len(picks)} user{'' if len(picks) == 1 else 's'}.")
    finally:
        db.close()


if __name__ == "__main__":
    main(sys.argv[1:])
