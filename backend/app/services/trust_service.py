"""Module 8 — trust: how much an account or a business has shown it can be relied on.

Trust controls reach (BR-25): anyone can post, but only trusted content spreads. The
scores are internal and never shown as a number (decision D9), and they're worked out when
needed from what's already stored, so there is nothing to keep in step.

* Account trust (0 to 1) is how much a person's review counts in a rating. A brand-new
  account starts at 0.2, so five of them weigh as much as one established reviewer.
* Business trust (0 to 1), with the Verified badge, decides whether a business gets the
  spotlight for new places and may send pushes (`has_reach`).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, literal_column, select, union_all
from sqlalchemy.orm import Session

from app.models.business import BusinessProfile
from app.models.chat import ConversationReport, ConversationReportStatus
from app.models.moderation import (
    ActionKind,
    BusinessReport,
    BusinessReportReason,
    BusinessReportStatus,
    FlagStatus,
    FlagTarget,
    ModerationAction,
    ModerationFlag,
)
from app.models.notification import NotificationKind
from app.models.review import ReportStatus, Review, ReviewReport
from app.models.user import User
from app.services import notification_service as ns
from app.services.moderation_rules import HINT_RULES
from app.services.moderation_service import Job, account_status, aware, now_utc

# How an account earns trust. Adds up to 1.
ACCOUNT_WEIGHTS = {
    "start": 0.2,
    "age": 0.4,  # grows over the first 90 days
    "sign_in": 0.2,  # a verified email or Google, once the account is a week old
    "history": 0.2,  # reviews that stayed up for 30 days: full at 3
}
AGE_FULL_DAYS = 90
SIGN_IN_AFTER = timedelta(days=7)
HISTORY_AFTER = timedelta(days=30)
HISTORY_FULL = 3
REMOVED_REVIEW = 0.5  # multiplies the score, once per review a moderator removed
WARNING = 0.7
WARNING_LASTS = timedelta(days=90)

# How a business earns and loses it. Capped to 0..1.
BUSINESS_WEIGHTS = {
    "start": 0.3,
    "verified": 0.4,
    "owner": 0.2,  # times the owner's account trust
    "reviews": 0.1,  # at least 1.0 worth of trusted reviews
    "report": -0.15,  # per open report but "Not actually new", times its weight (`report_weight`)
    "flag": -0.2,  # an open automatic flag on the listing
    "upheld": -0.3,  # a report about it that an admin upheld
}
# How much someone's past reports bore out (FR-19): times their trust, that's a report's
# weight. It starts in the middle and moves as admins decide on their reports.
RECORD_START = 0.5
RECORD_BEST = 1.0
RECORD_WORST = 0.25
REACH_TRUST = 0.6  # needed, with the badge, for the spotlight and pushes
ALERT_DAYS = 30


@dataclass(frozen=True)
class Standing:
    """How far an account can be relied on."""

    trust: float = 0.0
    record: float = RECORD_START  # of its reports

    @property
    def report_weight(self) -> float:
        return self.trust * self.record


def _record(upheld: int, dismissed: int) -> float:
    share = (upheld + 1) / (upheld + dismissed + 2)  # 0.5 with nothing decided yet
    room = RECORD_BEST - RECORD_START if share >= 0.5 else RECORD_START - RECORD_WORST
    return RECORD_START + (share - 0.5) * 2 * room


def account_trust(db: Session, user_ids: Iterable[int], now: datetime | None = None
                  ) -> dict[int, float]:
    """{user id: trust}, in two queries however many accounts there are."""
    return {user_id: s.trust for user_id, s in standings(db, user_ids, now).items()}


# Reports count for or against whoever made them, by how an admin decided.
_DECIDED = (
    (ReviewReport, ReportStatus.removed, ReportStatus.dismissed),
    (ConversationReport, ConversationReportStatus.removed, ConversationReportStatus.dismissed),
    (BusinessReport, BusinessReportStatus.actioned, BusinessReportStatus.dismissed),
)


def standings(db: Session, user_ids: Iterable[int], now: datetime | None = None
              ) -> dict[int, Standing]:
    """{user id: standing}, in two queries however many accounts there are."""
    now = now or now_utc()
    ids = set(user_ids)
    if not ids:
        return {}
    history: dict[str, Counter] = defaultdict(Counter)
    for kind, user_id, count in db.execute(union_all(
        select(literal_column("'lasted'"), Review.user_id, func.count()).where(
            Review.user_id.in_(ids), Review.deleted_at.is_(None), Review.is_approved.is_(True),
            Review.created_at <= now - HISTORY_AFTER).group_by(Review.user_id),
        select(literal_column("'removed'"), Review.user_id, func.count()).where(
            Review.user_id.in_(ids), Review.is_approved.is_(False), Review.held_at.is_(None),
        ).group_by(Review.user_id),
        select(literal_column("'warned'"), ModerationAction.subject_user_id, func.count()).where(
            ModerationAction.subject_user_id.in_(ids),
            ModerationAction.action == ActionKind.warn_user,
            ModerationAction.created_at >= now - WARNING_LASTS,
        ).group_by(ModerationAction.subject_user_id),
        *(select(literal_column(f"'{kind}'"), report.reporter_id, func.count()).where(
            report.reporter_id.in_(ids), report.status == decided).group_by(report.reporter_id)
          for report, upheld, dismissed in _DECIDED
          for kind, decided in (("upheld", upheld), ("dismissed", dismissed))),
    )):
        history[kind][user_id] += count
    lasted, removed, warned = history["lasted"], history["removed"], history["warned"]
    w = ACCOUNT_WEIGHTS
    out = {}
    for user in db.scalars(select(User).where(User.id.in_(ids))):
        if account_status(user, now) != "active":
            out[user.id] = Standing()
            continue
        age = now - (aware(user.created_at) or now)
        trust = w["start"] + w["age"] * min(1.0, max(0.0, age / timedelta(days=AGE_FULL_DAYS)))
        if (user.is_verified or user.google_id) and age >= SIGN_IN_AFTER:
            trust += w["sign_in"]
        trust += w["history"] * min(1.0, lasted.get(user.id, 0) / HISTORY_FULL)
        trust *= REMOVED_REVIEW ** removed.get(user.id, 0)
        trust *= WARNING ** warned.get(user.id, 0)
        out[user.id] = Standing(round(min(1.0, trust), 3),
                                _record(history["upheld"][user.id],
                                        history["dismissed"][user.id]))
    return out


def business_trust(db: Session, businesses: Iterable[BusinessProfile],
                   now: datetime | None = None) -> dict[int, float]:
    """{business id: trust}, in a fixed number of queries."""
    now = now or now_utc()
    businesses = list(businesses)
    ids = [b.id for b in businesses]
    if not ids:
        return {}
    # {business id: user ids} for each kind of row, in one query.
    found: dict[str, dict[int, list[int]]] = {
        kind: defaultdict(list) for kind in ("author", "open", "upheld", "flag")}
    for kind, business_id, user_id in db.execute(union_all(
        select(literal_column("'author'"), Review.business_id, Review.user_id).where(
            Review.business_id.in_(ids), Review.deleted_at.is_(None),
            Review.is_approved.is_(True)),
        select(literal_column("'open'"), BusinessReport.business_id,
               BusinessReport.reporter_id).where(
            BusinessReport.business_id.in_(ids),
            BusinessReport.status == BusinessReportStatus.open,
            # "Not actually new" only costs it "New", and only once an admin agrees.
            BusinessReport.reason != BusinessReportReason.not_new),
        select(literal_column("'upheld'"), BusinessReport.business_id,
               BusinessReport.reporter_id).where(
            BusinessReport.business_id.in_(ids),
            BusinessReport.status == BusinessReportStatus.actioned,
            BusinessReport.reason != BusinessReportReason.not_new),
        select(literal_column("'flag'"), ModerationFlag.business_id,
               literal_column("0")).where(
            ModerationFlag.business_id.in_(ids), ModerationFlag.status == FlagStatus.open,
            ModerationFlag.rule.not_in(HINT_RULES),
            ModerationFlag.target_type.in_([FlagTarget.business, FlagTarget.offer,
                                            FlagTarget.campaign])),
    )):
        found[kind][business_id].append(user_id)
    nobody = Standing()
    people = standings(db, {b.owner_id for b in businesses}.union(
        *(users for kind in ("author", "open") for users in found[kind].values())), now)

    def everyone(kind: str, business_id: int) -> list[Standing]:
        return [people.get(u, nobody) for u in found[kind].get(business_id, ())]

    w = BUSINESS_WEIGHTS
    out = {}
    for b in businesses:
        trust = w["start"] + w["owner"] * people.get(b.owner_id, nobody).trust
        if b.is_verified:
            trust += w["verified"]
        if sum(p.trust for p in everyone("author", b.id)) >= 1:
            trust += w["reviews"]
        trust += w["report"] * sum(p.report_weight for p in everyone("open", b.id))
        if b.id in found["upheld"]:
            trust += w["upheld"]
        if b.id in found["flag"]:
            trust += w["flag"]
        out[b.id] = round(max(0.0, min(1.0, trust)), 3)
    return out


def reach(b: BusinessProfile, trust: float) -> bool:
    """Whether a business may be in the spotlight and send pushes (BR-25)."""
    return bool(b.is_verified and b.suspended_at is None and b.held_at is None
                and trust >= REACH_TRUST)


def has_reach(db: Session, b: BusinessProfile, now: datetime | None = None) -> bool:
    return b.is_verified and reach(b, business_trust(db, [b], now).get(b.id, 0.0))


def announce(db: Session, b: BusinessProfile, *, now: datetime | None = None) -> Job | None:
    """The "New on Khojlo" push, once: when the business is public, verified and trusted.

    Until 10 Dec 2026 it went out the moment a listing was created, before any check, so a
    fake brand could reach everyone interested in its category."""
    from app.services.business_service import is_new_business  # avoids an import cycle

    now = now or now_utc()
    if (b.announced_at is not None or not b.is_published or b.category is None
            or not is_new_business(b, now) or not has_reach(db, b, now)):
        return None
    b.announced_at = now
    category = b.category_label or b.category.name
    return ns.notify(
        db, ns.users_interested_in(db, b), NotificationKind.new_business,
        title=f"New on Khojlo: {b.name}",
        body=ns.snippet(b.tagline) if b.tagline else f"A new place in {category}",
        route=ns.business_route(b), now=now)


def raise_alert(b: BusinessProfile, now: datetime | None = None) -> None:
    """Tell visitors for a while that fake reviews were removed. Neutral on purpose: a
    rival may have bought them (decision D10)."""
    b.alert_until = (now or now_utc()) + timedelta(days=ALERT_DAYS)


def alert_is_on(b: BusinessProfile, now: datetime | None = None) -> bool:
    until = aware(b.alert_until)
    return until is not None and until > (now or now_utc())
