"""Module 8 — the numbers on the admin panel's Trust card: is moderation working?

* **Prevalence**: of all the business pages people opened, the share that were showing
  something later removed. Lower is better. It's an estimate: reviews have no view count
  of their own, so a fake review is taken as seen on every view of its page while it was up.
* **Found first**: of what was removed, the share nobody had to report.
* **Seen before removal**: how many page views a removed thing got, at the median.
* **Honest owners held up**: of the new listings, the share held and then let through.
"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.business import BusinessProfile
from app.models.engagement import BusinessView
from app.models.moderation import (
    ActionKind,
    BusinessReport,
    FlagTarget,
    ModerationAction,
    ModerationFlag,
)
from app.models.review import Review, ReviewReport
from app.schemas.admin import RuleTestOut, TrustMetricsOut
from app.services import ring_service
from app.services.moderation_service import aware, now_utc

DAYS = 30
EVAL_RESULT = Path(__file__).resolve().parents[2] / "evals" / "moderation" / "last_run.json"


def _earliest(rows) -> dict[int, datetime]:
    out: dict[int, datetime] = {}
    for key, at in rows:
        at = aware(at)
        out[key] = min(at, out.get(key, at))
    return out


def _share(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def rule_test() -> RuleTestOut | None:
    """The last red-team run (`python -m evals.moderation.run`), if there's been one."""
    try:
        r = json.loads(EVAL_RESULT.read_text(encoding="utf-8"))
        return RuleTestOut(
            cases=r["bad"], caught_before=r["then"]["caught"], caught=r["now"]["caught"],
            false_alarms=r["now"]["false_alarms"], fresh_cases=r["fresh"]["bad"],
            fresh_caught_before=r["fresh"]["then_caught"], fresh_caught=r["fresh"]["caught"],
            fresh_false_alarms=r["fresh"]["false_alarms"])
    except (OSError, ValueError, KeyError):
        return None


def build(db: Session, *, now: datetime | None = None, days: int = DAYS) -> TrustMetricsOut:
    now = now or now_utc()
    since = now - timedelta(days=days)

    # What was removed in the period: (business, up from, up until, kind, id).
    removed: list[tuple[int, datetime, datetime, str, int]] = []
    ended = {(kind, target): aware(at) for kind, target, at in db.execute(select(
        ModerationAction.target_type, ModerationAction.target_id, ModerationAction.created_at,
    ).where(ModerationAction.created_at >= since, ModerationAction.action.in_(
        [ActionKind.remove_review, ActionKind.suspend_business])))}
    # A review hidden at once stopped being seen then, not when an admin confirmed it.
    hidden = _earliest(db.execute(select(
        ModerationAction.target_id, ModerationAction.created_at,
    ).where(ModerationAction.action == ActionKind.hide_review)))
    review_ids = [t for k, t in ended if k == "review"]
    business_ids = [t for k, t in ended if k == "business"]
    for r_id, b_id, created in db.execute(select(
            Review.id, Review.business_id, Review.created_at).where(Review.id.in_(review_ids))):
        until = min(ended[("review", r_id)], hidden.get(r_id, ended[("review", r_id)]))
        removed.append((b_id, aware(created), until, "review", r_id))
    for b_id, created in db.execute(select(
            BusinessProfile.id, BusinessProfile.created_at).where(
            BusinessProfile.id.in_(business_ids))):
        removed.append((b_id, aware(created), ended[("business", b_id)], "business", b_id))

    views_total = db.scalar(select(func.count(BusinessView.id)).where(
        BusinessView.created_at >= since)) or 0
    views: dict[int, list[datetime]] = defaultdict(list)
    for b_id, at in db.execute(select(BusinessView.business_id, BusinessView.created_at).where(
            BusinessView.created_at >= since,
            BusinessView.business_id.in_({r[0] for r in removed}))):
        views[b_id].append(aware(at))
    windows: dict[int, list[tuple[datetime, datetime]]] = defaultdict(list)
    for b_id, start, end, _, _ in removed:
        windows[b_id].append((start, end))
    bad_views = sum(1 for b_id, times in views.items() for at in times
                    if any(start <= at < end for start, end in windows[b_id]))
    seen = [sum(1 for at in views[b_id] if start <= at < end)
            for b_id, start, end, _, _ in removed]

    reported = {
        "review": _earliest(db.execute(select(ReviewReport.review_id, ReviewReport.created_at))),
        "business": _earliest(db.execute(
            select(BusinessReport.business_id, BusinessReport.created_at))),
    }
    flagged = {kind: _earliest(db.execute(select(
        ModerationFlag.target_id, ModerationFlag.created_at,
    ).where(ModerationFlag.target_type == target))) for kind, target in (
        ("review", FlagTarget.review), ("business", FlagTarget.business))}

    def found_first(kind: str, target: int, until: datetime) -> bool:
        report, flag = reported[kind].get(target), flagged[kind].get(target)
        return report is None or report > until or (flag is not None and flag <= report)

    first = sum(found_first(kind, target, until) for _, _, until, kind, target in removed)

    def actions(kind: ActionKind) -> int:
        return db.scalar(select(func.count(func.distinct(ModerationAction.target_id))).where(
            ModerationAction.action == kind, ModerationAction.created_at >= since)) or 0

    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    new_listings = count(BusinessProfile, BusinessProfile.created_at >= since)
    let_through = actions(ActionKind.release_business)
    return TrustMetricsOut(
        days=days, views=views_total, removed=len(removed),
        prevalence=_share(bad_views, views_total),
        found_first=_share(first, len(removed)),
        seen_before_removal=statistics.median(seen) if seen else None,
        new_listings=new_listings, honest_held=let_through,
        honest_held_share=_share(min(let_through, new_listings), new_listings),
        held_now=count(BusinessProfile, BusinessProfile.held_at.is_not(None)),
        hidden_now=count(Review, Review.held_at.is_not(None), Review.deleted_at.is_(None))
        + count(Review, Review.reply_held_at.is_not(None), Review.deleted_at.is_(None)),
        rings_now=len(ring_service.rings(db, now)),
        rule_test=rule_test(),
    )
