"""Module 8 — review rings: groups of accounts that review the same businesses together.

One fake review looks like any other, but a group gives itself away. A ring is 3 or more
accounts that each reviewed the same 3 or more businesses, within 14 days of each other,
all praising (4-5★) or all attacking (1-2★). And that has to be most of what they do: real
regulars of the same places also review other places, which is why the demo reviewers in
the seed don't look like one.

Rings are worked out when an admin opens the list, so there's nothing to keep in step.
Nothing is removed automatically: the admin removes a whole ring in one click.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import combinations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import BusinessProfile
from app.models.moderation import (
    ActionKind,
    FlagStatus,
    FlagTarget,
    ModerationAction,
    ModerationFlag,
    ModerationReason,
)
from app.models.notification import NotificationKind
from app.models.review import ReportStatus, Review, ReviewReport
from app.models.user import User
from app.services import review_service as rs
from app.services import trust_service as ts
from app.services.moderation_service import Job, aware, log_action, notice, now_utc

MIN_ACCOUNTS = 3
MIN_BUSINESSES = 3
TOGETHER = timedelta(days=14)
LOOK_BACK = timedelta(days=90)
MOSTLY = 0.5  # at least this share of each account's reviews are the shared ones


@dataclass(frozen=True)
class Ring:
    id: str  # the same accounts and lean always give the same id
    praise: bool  # 4-5★, or 1-2★
    accounts: tuple[int, ...]
    businesses: tuple[int, ...]
    reviews: tuple[int, ...]


def find(reviews: list[Review]) -> list[Ring]:
    """The rings among these reviews (recent ones that are still up)."""
    totals: dict[int, int] = defaultdict(int)
    by_lean: dict[bool, dict[int, dict[int, Review]]] = {True: defaultdict(dict),
                                                         False: defaultdict(dict)}
    for r in reviews:
        totals[r.user_id] += 1
        if r.rating != 3:
            by_lean[r.rating >= 4][r.user_id][r.business_id] = r

    rings: list[Ring] = []
    for praise, people in by_lean.items():
        people = {u: mine for u, mine in people.items() if len(mine) >= MIN_BUSINESSES}

        def shared(users: tuple[int, ...]) -> set[int]:
            """Businesses all of them reviewed within the window."""
            common = set.intersection(*(set(people[u]) for u in users))
            out = set()
            for b in common:
                times = [aware(people[u][b].created_at) for u in users]
                if max(times) - min(times) <= TOGETHER:
                    out.add(b)
            return out

        def is_ring(users: tuple[int, ...]) -> bool:
            common = len(shared(users))
            return common >= MIN_BUSINESSES and all(common >= MOSTLY * totals[u] for u in users)

        # Grow each suspicious pair into the largest group that still holds together.
        groups: list[tuple[int, ...]] = []
        for pair in combinations(sorted(people), 2):
            if not is_ring(pair):
                continue
            group = pair
            for u in sorted(people):
                if u not in group and is_ring(tuple(sorted((*group, u)))):
                    group = tuple(sorted((*group, u)))
            if len(group) >= MIN_ACCOUNTS and group not in groups:
                groups.append(group)
        seen: set[int] = set()
        for group in sorted(groups, key=lambda g: (-len(g), g)):
            if seen & set(group):
                continue  # part of a bigger ring already found
            seen |= set(group)
            businesses = tuple(sorted(shared(group)))
            rings.append(Ring(
                id=("up-" if praise else "down-") + "-".join(map(str, group)), praise=praise,
                accounts=group, businesses=businesses,
                reviews=tuple(sorted(people[u][b].id for u in group for b in businesses))))
    return rings


def rings(db: Session, now: datetime | None = None) -> list[Ring]:
    """Rings an admin hasn't already decided weren't one."""
    now = now or now_utc()
    recent = list(db.scalars(rs.active_reviews().where(Review.created_at >= now - LOOK_BACK)))
    fine = set(db.scalars(select(ModerationAction.note).where(
        ModerationAction.action == ActionKind.dismiss_ring)))
    return [r for r in find(recent) if r.id not in fine]


def get(db: Session, ring_id: str, now: datetime | None = None) -> Ring | None:
    return next((r for r in rings(db, now) if r.id == ring_id), None)


def remove(db: Session, admin: User, ring: Ring, *, note: str = "",
           now: datetime | None = None) -> list[Job]:
    """Remove every review of the ring, alert visitors of those pages, and tell each
    account once. The businesses' owners aren't punished: a rival may be behind it (D10)."""
    now = now or now_utc()
    reviews = list(db.scalars(select(Review).where(Review.id.in_(ring.reviews))))
    for review in reviews:
        review.is_approved, review.held_at = False, None
        log_action(db, admin=admin, action=ActionKind.remove_review, target_type="review",
                   target_id=review.id, subject_user_id=review.user_id,
                   reason=ModerationReason.fake, note="Part of a group of fake reviews.", now=now)
    db.flush()
    for flag in db.scalars(select(ModerationFlag).where(
            ModerationFlag.target_type == FlagTarget.review,
            ModerationFlag.target_id.in_(ring.reviews),
            ModerationFlag.status == FlagStatus.open)):
        flag.status, flag.resolved_at, flag.resolved_by_id = FlagStatus.actioned, now, admin.id
    for report in db.scalars(select(ReviewReport).where(
            ReviewReport.review_id.in_(ring.reviews),
            ReviewReport.status == ReportStatus.open)):
        report.status, report.resolved_at = ReportStatus.removed, now
        report.resolved_by_id = admin.id
    for b in db.scalars(select(BusinessProfile).where(
            BusinessProfile.id.in_({r.business_id for r in reviews}))):
        ts.raise_alert(b, now)
        rs.refresh_rating(db, b, now=now)
    log_action(db, admin=admin, action=ActionKind.remove_ring, target_type="ring",
               target_id=ring.accounts[0], reason=ModerationReason.fake,
               note=f"{len(ring.accounts)} accounts, {len(reviews)} reviews, "
                    f"{len(ring.businesses)} businesses. {note}".strip(), now=now)
    jobs = [notice(db, user, NotificationKind.account, "Your reviews were removed",
                   "Several of your reviews look like they were written as part of a group, "
                   "so Khojlo’s team removed them. Tap to read the Community Guidelines.",
                   now=now)
            for user in db.scalars(select(User).where(User.id.in_(ring.accounts)))]
    return [j for j in jobs if j is not None]


def dismiss(db: Session, admin: User, ring: Ring, *, now: datetime | None = None) -> None:
    """An admin looked and it isn't a ring: don't list these accounts again."""
    log_action(db, admin=admin, action=ActionKind.dismiss_ring, target_type="ring",
               target_id=ring.accounts[0], note=ring.id, now=now)
