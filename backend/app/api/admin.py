"""Module 8 — the admin panel API (SRS FR-14, FR-15, FR-19, UC-12, SEC-3; SDD Admin
`verifyBusiness()` / `moderateContent()`, Algorithms 9 and 10).

Every endpoint needs an admin account. Every change is written to the audit log and
the people affected are told.

* **Overview**: queue sizes, today's numbers, 14-day activity and the latest actions.
* **Businesses**: verification queue (businesses the automatic checks referred),
  recently auto-verified ones to spot-check, decisions, suspension.
* **Reports**: what users reported (reviews, conversations, businesses), grouped per item;
  uphold (remove the content) or dismiss (keep it), optionally acting on the account.
* **Flags**: what the automatic rules noticed; uphold or dismiss the same way.
* **Trust** (Module 8 at 100%): review rings, removed whole; listings held before they go
  live; and how well moderation is doing.
* **Users**: find accounts; warn, suspend, ban or lift.
* **Activity**: the audit log.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import case, func, literal, or_, select, union_all
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import get_current_admin
from app.core.database import get_db
from app.models.activity import EventKind, UserEvent
from app.models.business import BusinessProfile, Offer
from app.models.campaign import Campaign
from app.models.chat import (
    Conversation,
    ConversationReport,
    ConversationReportReason,
    ConversationReportStatus,
    Message,
)
from app.models.moderation import (
    ActionKind,
    BusinessReport,
    BusinessReportReason,
    BusinessReportStatus,
    FlagStatus,
    FlagTarget,
    ModerationAction,
    ModerationFlag,
    VerificationStatus,
)
from app.models.review import ReportReason, ReportStatus, Review, ReviewReport
from app.models.user import User, UserRole
from app.schemas.admin import (
    ActionOut,
    ActionPage,
    AdminBusinessBrief,
    AdminBusinessDetail,
    AdminBusinessRow,
    AdminConversation,
    AdminMessage,
    AdminPerson,
    AdminReview,
    AdminUserDetail,
    AdminUserRow,
    BusinessPage,
    DayCount,
    FeedRowStats,
    FeedStatsOut,
    FlagOut,
    FlagPage,
    NewIn,
    NoteIn,
    OverviewOut,
    ReportDetail,
    ReportEntry,
    ReportItem,
    ReportKind,
    ReportPage,
    ResolveIn,
    RingOut,
    RingPage,
    RingReview,
    SuspendIn,
    TrustMetricsOut,
    UserActionIn,
    UserPage,
    VerificationDecisionIn,
)
from app.schemas.moderation import CheckOut
from app.services import hold_service as hold
from app.services import moderation_service as ms
from app.services import ring_service, trust_metrics
from app.services import verification_service as vs
from app.services import trust_service as ts
from app.services.business_service import is_new_business, photo_out
from app.services.hours import to_local
from app.services.moderation_rules import HIDE_RULES, HOLD_RULES
from app.services.review_service import display_name

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(get_current_admin)])

RECENT_DAYS = 7
CHART_DAYS = 14
MAX_MESSAGES = 500

ACTION_LABELS = {
    ActionKind.auto_verify: "Verified automatically",
    ActionKind.refer: "Referred for review",
    ActionKind.unverify: "Removed the badge (name or location changed)",
    ActionKind.approve: "Verified a business",
    ActionKind.reject: "Declined verification",
    ActionKind.request_info: "Asked the owner for more",
    ActionKind.revoke: "Revoked a Verified badge",
    ActionKind.review_requested: "Owner asked for another look",
    ActionKind.remove_review: "Removed a review",
    ActionKind.close_conversation: "Closed a conversation",
    ActionKind.deactivate_offer: "Switched off an offer",
    ActionKind.unpublish_campaign: "Unpublished a campaign",
    ActionKind.suspend_business: "Suspended a business",
    ActionKind.reinstate_business: "Reinstated a business",
    ActionKind.dismiss_report: "Dismissed a report",
    ActionKind.dismiss_flag: "Dismissed a flag",
    ActionKind.hide_review: "Hid a review until it’s checked",
    ActionKind.restore_review: "Put a review back",
    ActionKind.hide_reply: "Hid an owner’s reply until it’s checked",
    ActionKind.restore_reply: "Put an owner’s reply back",
    ActionKind.remove_reply: "Removed an owner’s reply",
    ActionKind.hold_business: "Held a listing until it’s checked",
    ActionKind.release_business: "Let a held listing through",
    ActionKind.remove_ring: "Removed a group of fake reviews",
    ActionKind.dismiss_ring: "Decided a group of reviewers is fine",
    ActionKind.revoke_new: "Took “New” away",
    ActionKind.restore_new: "Gave “New” back",
    ActionKind.warn_user: "Warned an account",
    ActionKind.suspend_user: "Suspended an account",
    ActionKind.ban_user: "Banned an account",
    ActionKind.lift_suspension: "Lifted a suspension or ban",
}

REVIEW_REASON_LABELS = {
    ReportReason.spam: "Spam or advertising",
    ReportReason.fake: "Fake — not a real visit",
    ReportReason.offensive: "Offensive or abusive",
    ReportReason.other: "Something else",
}
CONVERSATION_REASON_LABELS = {
    ConversationReportReason.spam: "Spam or advertising",
    ConversationReportReason.harassment: "Harassment or abuse",
    ConversationReportReason.review_threat: "Threatened a bad review",
    ConversationReportReason.scam: "A scam or fraud",
    ConversationReportReason.other: "Something else",
}
BUSINESS_REASON_LABELS = {
    BusinessReportReason.scam: "A scam or fraud",
    BusinessReportReason.prohibited: "Adult content or prohibited items",
    BusinessReportReason.fake: "Not a real business",
    BusinessReportReason.not_new: "Not actually new",
    BusinessReportReason.impersonation: "Pretending to be another business or Khojlo",
    BusinessReportReason.wrong_info: "Wrong information",
    BusinessReportReason.offensive: "Offensive content",
    BusinessReportReason.other: "Something else",
}


# Flags that only question "New": upholding one takes that away, and the listing stays up.
NEW_RULES = ("not_new", "listed_before", "own_copy", "date_changed")
TAKE_NEW_AWAY = "Take “New” away"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _run(background_tasks: BackgroundTasks, jobs) -> None:
    for job in jobs:
        if job is not None:
            background_tasks.add_task(job)


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")


def _refused(exc: ms.ModerationError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


# ─────────────── presentation ───────────────
def person_out(user: User, now: datetime | None = None) -> AdminPerson:
    state = ms.account_status(user, now)
    return AdminPerson(
        id=user.id, full_name=user.full_name, email=user.email, role=user.role,
        initials=user.initials, tone=user.avatar_tone, avatar=photo_out(user.avatar),
        email_verified=bool(user.is_verified), status=state,
        suspended_until=ms.aware(user.suspended_until) if state == "suspended" else None,
        suspension_reason=ms.reason_label(user.suspension_reason) if state != "active" else None,
        created_at=user.created_at,
    )


def business_brief(b: BusinessProfile) -> AdminBusinessBrief:
    return AdminBusinessBrief(
        id=b.id, name=b.name, tone=b.tone, cover=photo_out(b.cover),
        category_label=b.category_label, address=b.address or "", owner_id=b.owner_id,
        owner_name=b.owner.full_name if b.owner else "",
        verification_status=b.verification_status, is_verified=b.is_verified,
        is_published=b.is_published, is_suspended=b.suspended_at is not None,
        suspension_reason=ms.reason_label(b.suspension_reason) if b.suspended_at else None,
        rating=b.rating or 0, review_count=b.review_count or 0, created_at=b.created_at,
        verified_at=b.verified_at,
        auto_verified=b.is_verified and b.verified_at is not None and b.verified_by_id is None,
        storefront=photo_out(b.storefront), is_held=b.held_at is not None,
        held_reason=b.held_reason or "",
    )


def _open_business_reports(db: Session, business_id: int) -> int:
    return db.scalar(select(func.count(BusinessReport.id)).where(
        BusinessReport.business_id == business_id,
        BusinessReport.status == BusinessReportStatus.open)) or 0


def business_row(db: Session, b: BusinessProfile) -> AdminBusinessRow:
    return business_rows(db, [b])[0]


def _grouped(db: Session, key, *where) -> dict[int, int]:
    """{key: count} in one grouped query."""
    return dict(db.execute(select(key, func.count()).where(*where).group_by(key)).all())


def business_rows(db: Session, businesses: list[BusinessProfile]) -> list[AdminBusinessRow]:
    """Rows for a page of businesses, with their open reports and flags counted in a
    few grouped queries (not a few per row: each query is a round trip to the database)."""
    if not businesses:
        return []
    ids = [b.id for b in businesses]
    owners = {b.owner_id for b in businesses}
    reports = _grouped(db, BusinessReport.business_id, BusinessReport.business_id.in_(ids),
                       BusinessReport.status == BusinessReportStatus.open)
    listing_flags = _grouped(
        db, ModerationFlag.business_id, ModerationFlag.business_id.in_(ids),
        ModerationFlag.status == FlagStatus.open,
        ModerationFlag.target_type.in_([FlagTarget.business, FlagTarget.offer,
                                        FlagTarget.campaign]))
    owner_flags = _grouped(
        db, ModerationFlag.target_id, ModerationFlag.target_type == FlagTarget.user,
        ModerationFlag.target_id.in_(owners), ModerationFlag.status == FlagStatus.open)
    return [
        AdminBusinessRow(**business_brief(b).model_dump(),
                         open_reports=reports.get(b.id, 0),
                         open_flags=listing_flags.get(b.id, 0) + owner_flags.get(b.owner_id, 0))
        for b in businesses
    ]


def _admin_list_options() -> tuple:
    """What a business row shows, loaded with the page instead of row by row."""
    return (joinedload(BusinessProfile.owner), joinedload(BusinessProfile.category),
            selectinload(BusinessProfile.photos))


class _Titles:
    """Human names for audit-log and flag targets, looked up once per request."""

    def __init__(self, db: Session):
        self.db = db
        self._cache: dict[tuple[str, int], str | None] = {}

    def __call__(self, target_type: str, target_id: int) -> str | None:
        key = (str(target_type), target_id)
        if key not in self._cache:
            self._cache[key] = self._lookup(*key)
        return self._cache[key]

    def _lookup(self, target_type: str, target_id: int) -> str | None:
        db = self.db
        if target_type == "business":
            b = db.get(BusinessProfile, target_id)
            return b.name if b else None
        if target_type == "review":
            r = db.get(Review, target_id)
            return f"Review of {r.business.name}" if r else None
        if target_type == "reply":
            r = db.get(Review, target_id)
            return f"{r.business.name}’s reply to a review" if r else None
        if target_type == "conversation":
            c = db.get(Conversation, target_id)
            return (f"Conversation between {display_name(c.customer.full_name)} and "
                    f"{c.business.name}") if c else None
        if target_type == "offer":
            o = db.get(Offer, target_id)
            return f"Offer “{o.title}” at {o.business.name}" if o else None
        if target_type == "campaign":
            c = db.get(Campaign, target_id)
            return f"Campaign “{c.name}” at {c.business.name}" if c else None
        if target_type == "user":
            u = db.get(User, target_id)
            return u.full_name if u else None
        return None


def action_out(entry: ModerationAction, titles: _Titles) -> ActionOut:
    subject = titles("user", entry.subject_user_id) if entry.subject_user_id else None
    return ActionOut(
        id=entry.id, action=entry.action, label=ACTION_LABELS.get(entry.action, entry.action),
        by=entry.admin.full_name if entry.admin else "Automatic checks",
        automatic=entry.admin_id is None, target_type=entry.target_type,
        target_id=entry.target_id, target_title=titles(entry.target_type, entry.target_id),
        subject_user_id=entry.subject_user_id, subject_name=subject, reason=entry.reason,
        reason_label=ms.reason_label(entry.reason) if entry.reason else None,
        note=entry.note or "", created_at=entry.created_at,
    )


def flag_out(flag: ModerationFlag, titles: _Titles) -> FlagOut:
    target = flag.target_type.value
    title = titles(target, flag.target_id) or f"{target.title()} #{flag.target_id}"
    return FlagOut(
        id=flag.id, target_type=flag.target_type, target_id=flag.target_id,
        target_title=title, business_id=flag.business_id, user_id=flag.user_id,
        user_name=titles("user", flag.user_id) if flag.user_id else None, rule=flag.rule,
        label=flag.label, detail=flag.detail, excerpt=flag.excerpt or "", status=flag.status,
        taken_down=flag.status == FlagStatus.open and flag.rule in (
            HOLD_RULES if flag.target_type == FlagTarget.business else HIDE_RULES),
        uphold_label=TAKE_NEW_AWAY if flag.rule in NEW_RULES else "",
        created_at=flag.created_at, resolved_at=flag.resolved_at,
    )


def _history(db: Session, target_type: str, target_id: int, titles: _Titles,
             limit: int = 30) -> list[ActionOut]:
    rows = db.scalars(select(ModerationAction).where(
        ModerationAction.target_type == target_type, ModerationAction.target_id == target_id,
    ).order_by(ModerationAction.created_at.desc(), ModerationAction.id.desc()).limit(limit))
    return [action_out(a, titles) for a in rows]


# ─────────────── overview ───────────────
@router.get("/overview", response_model=OverviewOut, summary="Queues, today and activity")
def overview(db: Session = Depends(get_db)) -> OverviewOut:
    now = _now()
    local_now = to_local(now)
    start_of_day = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_utc = start_of_day.astimezone(timezone.utc)
    week_ago = now - timedelta(days=RECENT_DAYS)

    # Every number on the overview in ONE query (scalar subqueries), and the 14-day
    # chart in one more: against a remote database, each query is a round trip.
    def count(model, *where):
        return select(func.count()).select_from(model).where(*where).scalar_subquery()

    def items(column, *where):
        """Reported items, not report rows: two reports of one review are one to look at."""
        return select(func.count(func.distinct(column))).where(*where).scalar_subquery()

    numbers = {
        "open_review": items(ReviewReport.review_id, ReviewReport.status == ReportStatus.open),
        "open_conversation": items(ConversationReport.conversation_id,
                                   ConversationReport.status == ConversationReportStatus.open),
        "open_business": items(BusinessReport.business_id,
                               BusinessReport.status == BusinessReportStatus.open),
        "pending_review": count(BusinessProfile,
                                BusinessProfile.verification_status == VerificationStatus.pending_review,
                                BusinessProfile.suspended_at.is_(None)),
        "needs_info": count(BusinessProfile,
                            BusinessProfile.verification_status == VerificationStatus.needs_info),
        "open_flags": count(ModerationFlag, ModerationFlag.status == FlagStatus.open),
        "suspended_accounts": count(User, User.is_banned.is_(False), User.suspended_until > now),
        "banned_accounts": count(User, User.is_banned.is_(True)),
        "suspended_businesses": count(BusinessProfile, BusinessProfile.suspended_at.is_not(None)),
        "held_businesses": count(BusinessProfile, BusinessProfile.held_at.is_not(None)),
        "users_total": count(User),
        "businesses_total": count(BusinessProfile),
        "verified_total": count(BusinessProfile, BusinessProfile.is_verified.is_(True)),
        "new_users_today": count(User, User.created_at >= today_utc),
        "new_businesses_today": count(BusinessProfile, BusinessProfile.created_at >= today_utc),
        "reviews_today": count(Review, Review.created_at >= today_utc),
        "messages_today": count(Message, Message.created_at >= today_utc),
        "auto_verified_week": count(ModerationAction,
                                    ModerationAction.action == ActionKind.auto_verify,
                                    ModerationAction.created_at >= week_ago),
    }
    row = db.execute(select(*(v.label(k) for k, v in numbers.items()))).one()
    n = {k: getattr(row, k) or 0 for k in numbers}
    open_review, open_conversation, open_business = (
        n["open_review"], n["open_conversation"], n["open_business"])

    chart_start = (start_of_day - timedelta(days=CHART_DAYS - 1)).astimezone(timezone.utc)
    buckets: dict[str, Counter] = {k: Counter() for k in ("users", "businesses", "reports",
                                                           "flags")}

    def since(name: str, column):
        return select(literal(name).label("kind"), column.label("at")).where(column >= chart_start)

    chart = union_all(
        since("users", User.created_at),
        since("businesses", BusinessProfile.created_at),
        since("reports", ReviewReport.created_at),
        since("reports", ConversationReport.created_at),
        since("reports", BusinessReport.created_at),
        since("flags", ModerationFlag.created_at),
    )
    for kind, created in db.execute(chart):
        if isinstance(created, str):  # SQLite returns text from a UNION
            created = datetime.fromisoformat(created)
        buckets[kind][to_local(ms.aware(created)).date()] += 1
    daily = []
    for i in range(CHART_DAYS - 1, -1, -1):
        day = (start_of_day - timedelta(days=i)).date()
        daily.append(DayCount(day=day, label=day.strftime("%a"),
                              **{k: buckets[k][day] for k in buckets}))

    titles = _Titles(db)
    recent = db.scalars(select(ModerationAction).order_by(
        ModerationAction.created_at.desc(), ModerationAction.id.desc()).limit(10))
    return OverviewOut(
        **{k: n[k] for k in ("pending_review", "needs_info", "open_flags", "suspended_accounts",
                             "banned_accounts", "suspended_businesses", "held_businesses",
                             "users_total",
                             "businesses_total", "verified_total", "new_users_today",
                             "new_businesses_today", "reviews_today", "messages_today",
                             "auto_verified_week")},
        open_reports=open_review + open_conversation + open_business,
        open_review_reports=open_review,
        open_conversation_reports=open_conversation,
        open_business_reports=open_business,
        daily=daily,
        recent=[action_out(a, titles) for a in recent],
    )


# ─────────────── Module 10: the Home feed, by row ───────────────
FEED_ROWS = {
    "featured": "Featured find", "for_you": "For you", "because_you_saved": "Because you saved…",
    "new_near_you": "New near you", "trending": "Trending this week", "nearby": "Nearby",
    "more_for_you": "More for you",
}


@router.get("/feed", response_model=FeedStatsOut, summary="Home feed: shown and opened, by row")
def feed_stats(days: int = Query(default=RECENT_DAYS, ge=1, le=90),
               db: Session = Depends(get_db)) -> FeedStatsOut:
    """Counts only, never who did what (SEC-11). Impressions are logged by the server when
    /feed answers; taps by the app, with the row they came from."""
    since = _now() - timedelta(days=days)
    counts: dict[tuple[str, EventKind], int] = {
        (surface, kind): n for surface, kind, n in db.execute(
            select(UserEvent.surface, UserEvent.kind, func.count(UserEvent.id))
            .where(UserEvent.created_at >= since,
                   UserEvent.kind.in_([EventKind.impression, EventKind.tap]),
                   UserEvent.surface.in_(list(FEED_ROWS)))
            .group_by(UserEvent.surface, UserEvent.kind))
    }
    rows = []
    for key, title in FEED_ROWS.items():
        shown = counts.get((key, EventKind.impression), 0)
        opened = counts.get((key, EventKind.tap), 0)
        if shown or opened:
            rows.append(FeedRowStats(key=key, title=title, shown=shown, opened=opened,
                                     rate=round(opened / shown, 4) if shown else 0.0))
    choices = dict(db.execute(
        select(UserEvent.kind, func.count(UserEvent.id))
        .where(UserEvent.created_at >= since,
               UserEvent.kind.in_([EventKind.hide, EventKind.less_category]))
        .group_by(UserEvent.kind)).all())
    on = db.scalar(select(func.count()).select_from(User).where(
        User.personalized_feed.is_(True))) or 0
    total = db.scalar(select(func.count()).select_from(User)) or 0
    return FeedStatsOut(days=days, rows=rows, users_on=on, users_off=total - on,
                        hidden=choices.get(EventKind.hide, 0),
                        show_fewer=choices.get(EventKind.less_category, 0))


# ─────────────── businesses and verification (FR-14, UC-12, Algorithm 9) ───────────────
BusinessFilter = Literal["all", "pending_review", "needs_info", "rejected", "verified",
                         "unverified", "suspended", "held", "recently_verified"]


@router.get("/businesses", response_model=BusinessPage,
            summary="Businesses: the verification queue and everything else")
def list_businesses(
    status_filter: BusinessFilter = Query(default="all", alias="status"),
    q: str = Query(default="", max_length=100),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> BusinessPage:
    """`pending_review` is the queue the automatic checks referred (oldest first).
    `recently_verified` lists the last week's verifications to spot-check."""
    query = select(BusinessProfile)
    order = [BusinessProfile.created_at.desc(), BusinessProfile.id.desc()]
    if status_filter == "suspended":
        query = query.where(BusinessProfile.suspended_at.is_not(None))
    elif status_filter == "held":
        query = query.where(BusinessProfile.held_at.is_not(None))
        order = [BusinessProfile.held_at.asc(), BusinessProfile.id.asc()]
    elif status_filter == "recently_verified":
        query = query.where(BusinessProfile.is_verified.is_(True),
                            BusinessProfile.verified_at >= _now() - timedelta(days=RECENT_DAYS))
        order = [BusinessProfile.verified_at.desc(), BusinessProfile.id.desc()]
    elif status_filter != "all":
        query = query.where(BusinessProfile.verification_status == VerificationStatus(status_filter))
        if status_filter == "pending_review":
            query = query.where(BusinessProfile.suspended_at.is_(None))
            order = [BusinessProfile.created_at.asc(), BusinessProfile.id.asc()]
    if q.strip():
        query = query.where(BusinessProfile.name.ilike(f"%{q.strip()}%"))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = list(db.scalars(query.options(*_admin_list_options())
                           .order_by(*order).limit(limit).offset(offset)).unique())
    return BusinessPage(items=business_rows(db, rows), total=total)


def _business(db: Session, business_id: int) -> BusinessProfile:
    b = db.get(BusinessProfile, business_id)
    if b is None:
        raise _not_found("Business")
    return b


def _business_reports(db: Session, b: BusinessProfile) -> list[ReportEntry]:
    rows = db.scalars(select(BusinessReport).where(BusinessReport.business_id == b.id)
                      .order_by(BusinessReport.created_at.desc()))
    return [_business_report_entry(r) for r in rows]


def _business_report_entry(r: BusinessReport) -> ReportEntry:
    return ReportEntry(id=r.id, reason=r.reason.value,
                       reason_label=BUSINESS_REASON_LABELS.get(r.reason, r.reason.value),
                       note=r.note or "", reporter_id=r.reporter_id,
                       reporter_name=r.reporter.full_name if r.reporter else "",
                       status=r.status.value, created_at=r.created_at)


def _business_flags(db: Session, b: BusinessProfile, titles: _Titles) -> list[FlagOut]:
    rows = db.scalars(select(ModerationFlag).where(
        or_(
            (ModerationFlag.business_id == b.id)
            & ModerationFlag.target_type.in_([FlagTarget.business, FlagTarget.offer,
                                              FlagTarget.campaign]),
            (ModerationFlag.target_type == FlagTarget.user)
            & (ModerationFlag.target_id == b.owner_id),
        )
    ).order_by(ModerationFlag.created_at.desc()).limit(50))
    return [flag_out(f, titles) for f in rows]


def business_detail(db: Session, b: BusinessProfile) -> AdminBusinessDetail:
    titles = _Titles(db)
    verified_by = None
    if b.is_verified:
        admin = db.get(User, b.verified_by_id) if b.verified_by_id else None
        verified_by = admin.full_name if admin else "Automatic checks"
    owner_note = db.scalar(select(ModerationAction.note).where(
        ModerationAction.target_type == "business", ModerationAction.target_id == b.id,
        ModerationAction.action == ActionKind.review_requested,
    ).order_by(ModerationAction.created_at.desc(), ModerationAction.id.desc()).limit(1))
    return AdminBusinessDetail(
        **business_row(db, b).model_dump(),
        description=b.description or "", tagline=b.tagline or "", phone=b.phone,
        photos=[photo_out(p.media) for p in b.photos],
        latitude=b.latitude, longitude=b.longitude, storefront_at=b.storefront_at,
        verification_note=b.verification_note or "", verified_by=verified_by,
        owner_note=owner_note or None,
        checks=[CheckOut(key=c.key, label=c.label, passed=c.passed, hint=c.hint)
                for c in vs.checks(db, b)],
        owner=person_out(b.owner),
        is_new=is_new_business(b), opened_on=b.opened_on, is_branch=b.is_branch,
        new_revoked_at=b.new_revoked_at,
        flags=_business_flags(db, b, titles),
        reports=_business_reports(db, b),
        history=_history(db, "business", b.id, titles),
    )


@router.get("/businesses/{business_id}", response_model=AdminBusinessDetail)
def get_business(business_id: int, db: Session = Depends(get_db)) -> AdminBusinessDetail:
    return business_detail(db, _business(db, business_id))


@router.post("/businesses/{business_id}/verification", response_model=AdminBusinessDetail,
             summary="Approve, reject, ask for more, or revoke (Algorithm 9)")
def decide_verification(
    business_id: int,
    payload: VerificationDecisionIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminBusinessDetail:
    b = _business(db, business_id)
    try:
        jobs = vs.decide(db, admin, b, payload.decision, payload.note)
    except ms.ModerationError as exc:
        raise _refused(exc) from None
    db.commit()
    db.refresh(b)
    _run(background_tasks, jobs)
    return business_detail(db, b)


@router.post("/businesses/{business_id}/suspend", response_model=AdminBusinessDetail,
             summary="Take a listing down")
def suspend_business(
    business_id: int,
    payload: SuspendIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminBusinessDetail:
    b = _business(db, business_id)
    if b.suspended_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="This business is already suspended.")
    jobs = ms.suspend_business(db, admin, b, payload.reason, payload.note)
    db.commit()
    db.refresh(b)
    _run(background_tasks, jobs)
    return business_detail(db, b)


@router.post("/businesses/{business_id}/reinstate", response_model=AdminBusinessDetail,
             summary="Put a suspended listing back")
def reinstate_business(
    business_id: int,
    payload: NoteIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminBusinessDetail:
    b = _business(db, business_id)
    if b.suspended_at is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="This business isn’t suspended.")
    jobs = ms.reinstate_business(db, admin, b, payload.note)
    db.commit()
    db.refresh(b)
    _run(background_tasks, jobs)
    return business_detail(db, b)


@router.post("/businesses/{business_id}/release", response_model=AdminBusinessDetail,
             summary="Let a held listing through (BR-26)")
def release_business(
    business_id: int,
    payload: NoteIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminBusinessDetail:
    """An admin checked it: dismisses what holds it, so it isn't held again for that."""
    b = _business(db, business_id)
    if b.held_at is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="This business isn’t on hold.")
    now = _now()
    for flag in db.scalars(select(ModerationFlag).where(
            ModerationFlag.target_type == FlagTarget.business,
            ModerationFlag.target_id == b.id, ModerationFlag.status == FlagStatus.open,
            ModerationFlag.rule.in_(HOLD_RULES))):
        flag.status, flag.resolved_at, flag.resolved_by_id = FlagStatus.dismissed, now, admin.id
        ms.log_action(db, admin=admin, action=ActionKind.dismiss_flag, target_type="flag",
                      target_id=flag.id, subject_user_id=flag.user_id,
                      note=f"{flag.detail}. {payload.note}".strip(), now=now)
        ms.give_back_new(db, b, flag)
    db.flush()
    jobs = hold.sync_business(db, b, now=now) + vs.refresh(db, b, now=now)
    db.commit()
    db.refresh(b)
    _run(background_tasks, jobs)
    return business_detail(db, b)


@router.post("/businesses/{business_id}/new", response_model=AdminBusinessDetail,
             summary="Take “New” away, or give it back (BR-24)")
def set_new(
    business_id: int,
    payload: NewIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminBusinessDetail:
    b = _business(db, business_id)
    jobs = ms.set_new(db, admin, b, allowed=payload.allowed, note=payload.note)
    db.commit()
    db.refresh(b)
    _run(background_tasks, jobs)
    return business_detail(db, b)


# ─────────────── reports (FR-15, FR-19, Algorithm 10) ───────────────
ReportStatusFilter = Literal["open", "resolved", "all"]
_OPEN = {"review": ReportStatus.open, "conversation": ConversationReportStatus.open,
         "business": BusinessReportStatus.open}


def _report_rows(db: Session, kind: ReportKind, status_filter: ReportStatusFilter):
    model = {"review": ReviewReport, "conversation": ConversationReport,
             "business": BusinessReport}[kind]
    query = select(model)
    if status_filter == "open":
        query = query.where(model.status == _OPEN[kind])
    elif status_filter == "resolved":
        query = query.where(model.status != _OPEN[kind])
    return list(db.scalars(query))


def _target_id(kind: ReportKind, report) -> int:
    return {"review": lambda r: r.review_id, "conversation": lambda r: r.conversation_id,
            "business": lambda r: r.business_id}[kind](report)


def _reason_label(kind: ReportKind, reason) -> str:
    labels = {"review": REVIEW_REASON_LABELS, "conversation": CONVERSATION_REASON_LABELS,
              "business": BUSINESS_REASON_LABELS}[kind]
    return labels.get(reason, str(getattr(reason, "value", reason)))


def _report_item(db: Session, kind: ReportKind, target_id: int, reports: list
                 ) -> ReportItem | None:
    business_id = None
    if kind == "review":
        review = db.get(Review, target_id)
        if review is None:
            return None
        title = f"Review of {review.business.name} by {display_name(review.author.full_name)}"
        snippet, business_id = review.comment[:160], review.business_id
    elif kind == "conversation":
        c = db.get(Conversation, target_id)
        if c is None:
            return None
        title = f"{display_name(c.customer.full_name)} and {c.business.name}"
        snippet, business_id = next((r.note for r in reports if r.note), ""), c.business_id
    else:
        b = db.get(BusinessProfile, target_id)
        if b is None:
            return None
        title, snippet, business_id = b.name, b.tagline or b.address or "", b.id
    created = [ms.aware(r.created_at) for r in reports]
    return ReportItem(
        kind=kind, target_id=target_id, title=title, snippet=snippet,
        report_count=len({r.reporter_id for r in reports}),
        reasons=dict(Counter(_reason_label(kind, r.reason) for r in reports)),
        first_at=min(created), latest_at=max(created),
        open=any(r.status == _OPEN[kind] for r in reports), business_id=business_id,
    )


@router.get("/reports", response_model=ReportPage,
            summary="Reported reviews, conversations and businesses, grouped per item")
def list_reports(
    kind: Literal["all", "review", "conversation", "business"] = "all",
    status_filter: ReportStatusFilter = Query(default="open", alias="status"),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ReportPage:
    """Open items come most-reported first, counting each report by how far its maker can be
    relied on (FR-19), then oldest first; resolved ones newest first."""
    kinds: list[ReportKind] = ["review", "conversation", "business"] if kind == "all" else [kind]
    items: list[ReportItem] = []
    makers: dict[tuple[str, int], set[int]] = {}
    for k in kinds:
        grouped: dict[int, list] = defaultdict(list)
        for r in _report_rows(db, k, status_filter):
            grouped[_target_id(k, r)].append(r)
        for target_id, reports in grouped.items():
            if (item := _report_item(db, k, target_id, reports)) is not None:
                items.append(item)
                makers[k, target_id] = {r.reporter_id for r in reports}
    if status_filter == "open":
        people = ts.standings(db, set().union(*makers.values()))
        weight = {key: sum(people[u].report_weight for u in users if u in people)
                  for key, users in makers.items()}
        items.sort(key=lambda i: (-round(weight[i.kind, i.target_id], 3), -i.report_count,
                                  i.first_at))
    else:
        items.sort(key=lambda i: i.latest_at, reverse=True)
    return ReportPage(items=items[offset:offset + limit], total=len(items))


def _reports_for(db: Session, kind: ReportKind, target_id: int) -> list:
    model, column = {
        "review": (ReviewReport, ReviewReport.review_id),
        "conversation": (ConversationReport, ConversationReport.conversation_id),
        "business": (BusinessReport, BusinessReport.business_id),
    }[kind]
    return list(db.scalars(select(model).where(column == target_id)
                           .order_by(model.created_at.desc())))


def _entry(db: Session, kind: ReportKind, r) -> ReportEntry:
    reporter = db.get(User, r.reporter_id)
    return ReportEntry(id=r.id, reason=r.reason.value, reason_label=_reason_label(kind, r.reason),
                       note=r.note or "", reporter_id=r.reporter_id,
                       reporter_name=reporter.full_name if reporter else "",
                       status=r.status.value, created_at=r.created_at)


def _only_not_new(reports: list[BusinessReport]) -> bool:
    """Every open report says it isn't new, so that's all upholding them changes."""
    pending = [r for r in reports if r.status == BusinessReportStatus.open]
    return bool(pending) and all(r.reason == BusinessReportReason.not_new for r in pending)


def report_detail(db: Session, kind: ReportKind, target_id: int) -> ReportDetail:
    reports = _reports_for(db, kind, target_id)
    if not reports:  # admins see a conversation only because someone reported it (SEC-5)
        raise _not_found("Report")
    titles = _Titles(db)
    item = _report_item(db, kind, target_id, reports)
    if item is None:
        raise _not_found("Reported content")
    detail = ReportDetail(kind=kind, target_id=target_id, title=item.title, open=item.open,
                          reports=[_entry(db, kind, r) for r in reports])
    if kind == "review":
        review = db.get(Review, target_id)
        detail.review = AdminReview(
            id=review.id, rating=review.rating, comment=review.comment,
            photos=[photo_out(p.media) for p in review.photos], created_at=review.created_at,
            is_visible=review.is_approved and review.deleted_at is None,
            author=person_out(review.author), business=business_brief(review.business))
        detail.accounts = [person_out(review.author)]
        detail.flags = [flag_out(f, titles) for f in db.scalars(select(ModerationFlag).where(
            ModerationFlag.target_type == FlagTarget.review,
            ModerationFlag.target_id == review.id))]
        detail.history = _history(db, "review", review.id, titles)
    elif kind == "conversation":
        c = db.get(Conversation, target_id)
        owner = c.business.owner
        messages = list(db.scalars(select(Message).where(Message.conversation_id == c.id)
                                   .order_by(Message.id.desc()).limit(MAX_MESSAGES)))
        detail.conversation = AdminConversation(
            id=c.id, business=business_brief(c.business), customer=person_out(c.customer),
            owner=person_out(owner),
            messages=[AdminMessage(id=m.id, side="business" if m.from_business else "customer",
                                   body=m.body, photo=photo_out(m.photo), created_at=m.created_at)
                      for m in reversed(messages)],
            closed=c.closed_at is not None, blocked_by=c.blocked_by)
        # The reported side first: whoever didn't make the reports.
        reporters = {r.reporter_id for r in reports}
        people = [c.customer, owner]
        if c.customer.id in reporters and owner.id not in reporters:
            people.reverse()
        detail.accounts = [person_out(u) for u in people]
        detail.history = _history(db, "conversation", c.id, titles)
    else:
        b = db.get(BusinessProfile, target_id)
        detail.business = business_brief(b)
        detail.uphold_label = TAKE_NEW_AWAY if _only_not_new(reports) else ""
        detail.accounts = [person_out(b.owner)]
        detail.flags = _business_flags(db, b, titles)
        detail.history = _history(db, "business", b.id, titles)
    return detail


@router.get("/reports/{kind}/{target_id}", response_model=ReportDetail)
def get_report(kind: ReportKind, target_id: int, db: Session = Depends(get_db)) -> ReportDetail:
    return report_detail(db, kind, target_id)


def _settle_flags(db: Session, admin: User, target: FlagTarget, target_id: int,
                  now: datetime, *, except_id: int | None = None) -> None:
    """Once content is removed, its other open flags are settled too: nobody needs to
    decide on a review that's already gone."""
    for flag in db.scalars(select(ModerationFlag).where(
            ModerationFlag.target_type == target, ModerationFlag.target_id == target_id,
            ModerationFlag.status == FlagStatus.open)):
        if flag.id != except_id:
            flag.status, flag.resolved_at, flag.resolved_by_id = FlagStatus.actioned, now, admin.id


def _report_subject(db: Session, kind: ReportKind, target_id: int) -> tuple[str, str]:
    """What a reporter reported, in words they'll recognise, and its text if any."""
    if kind == "review":
        review = db.get(Review, target_id)
        return (f"A review of {review.business.name}", review.comment) if review else ("", "")
    if kind == "conversation":
        c = db.get(Conversation, target_id)
        return (f"A conversation about {c.business.name}", "") if c else ("", "")
    b = db.get(BusinessProfile, target_id)
    return (b.name, "") if b else ("", "")


def _settle_reports(db: Session, admin: User, kind: ReportKind, target_id: int,
                    now: datetime) -> list:
    """Upholding a flag removed reported content: resolve its open reports as upheld and
    tell the reporters, as if the report had been decided."""
    pending = [r for r in _reports_for(db, kind, target_id) if r.status == _OPEN[kind]]
    status_for = {"review": ReportStatus.removed, "conversation": ConversationReportStatus.removed,
                  "business": BusinessReportStatus.actioned}
    for r in pending:
        r.status, r.resolved_at, r.resolved_by_id = status_for[kind], now, admin.id
    reporters = [u for u in (db.get(User, r.reporter_id) for r in pending) if u is not None]
    if not reporters:
        return []
    subject, excerpt = _report_subject(db, kind, target_id)
    return ms.tell_reporters(db, reporters, upheld=True, what=kind, subject=subject,
                             excerpt=excerpt, now=now)


def _account_jobs(db: Session, admin: User, payload: ResolveIn, default: User | None,
                  allowed: list[User]) -> list:
    """The optional follow-up on the account behind the content."""
    if payload.account_action == "none":
        return []
    target = default
    if payload.account_user_id is not None:
        target = next((u for u in allowed if u.id == payload.account_user_id), None)
        if target is None:
            raise HTTPException(status_code=422, detail="Choose one of the accounts involved.")
    if target is None:
        raise HTTPException(status_code=422, detail="Choose which account to act on.")
    return ms.act_on_user(db, admin, target, payload.account_action, payload.reason,
                          payload.note, days=payload.suspend_days,
                          hide_reviews=payload.hide_reviews)


@router.post("/reports/{kind}/{target_id}/resolve", response_model=ReportDetail,
             summary="Uphold (remove the content) or dismiss (keep it)")
def resolve_report(
    kind: ReportKind,
    target_id: int,
    payload: ResolveIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ReportDetail:
    """SDD Algorithm 10. Upholding removes a review, closes a conversation or suspends a
    business. Every open report on the item is resolved and each reporter is told."""
    now = _now()
    pending = [r for r in _reports_for(db, kind, target_id) if r.status == _OPEN[kind]]
    if not pending:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="These reports have already been resolved.")
    uphold = payload.decision == "uphold"
    jobs: list = []
    business: BusinessProfile | None = None
    removed = uphold
    try:
        if kind == "review":
            review = db.get(Review, target_id)
            what, default, allowed = "review", review.author, [review.author]
            if uphold:
                jobs += ms.hide_review(db, admin, review, payload.reason, payload.note, now=now)
            new_status = ReportStatus.removed if uphold else ReportStatus.dismissed
        elif kind == "conversation":
            c = db.get(Conversation, target_id)
            what, default, allowed = "conversation", None, [c.customer, c.business.owner]
            if uphold:
                jobs += ms.close_conversation(db, admin, c, payload.reason, payload.note,
                                              now=now)
            new_status = (ConversationReportStatus.removed if uphold
                          else ConversationReportStatus.dismissed)
        else:
            business = db.get(BusinessProfile, target_id)
            what, default, allowed = "business", business.owner, [business.owner]
            if uphold and _only_not_new(pending):
                jobs += ms.set_new(db, admin, business, allowed=False, note=payload.note,
                                   now=now)
                removed = False
            elif uphold:
                jobs += ms.suspend_business(db, admin, business, payload.reason, payload.note,
                                            now=now)
            new_status = (BusinessReportStatus.actioned if uphold
                          else BusinessReportStatus.dismissed)
        jobs += _account_jobs(db, admin, payload, default, allowed)
    except ms.ModerationError as exc:
        raise _refused(exc) from None
    for r in pending:
        r.status, r.resolved_at, r.resolved_by_id = new_status, now, admin.id
    if removed and kind in ("review", "business"):
        _settle_flags(db, admin, FlagTarget(kind), target_id, now)
    if not uphold:
        ms.log_action(db, admin=admin, action=ActionKind.dismiss_report, target_type=kind,
                      target_id=target_id, reason=payload.reason, note=payload.note, now=now)
        if business is not None:
            jobs += vs.refresh(db, business, now=now)  # a cleared record may now pass
    reporters = [u for u in (db.get(User, r.reporter_id) for r in pending) if u is not None]
    subject, excerpt = _report_subject(db, kind, target_id)
    jobs += ms.tell_reporters(db, reporters, upheld=uphold, what=what, subject=subject,
                              excerpt=excerpt, now=now)
    db.commit()
    _run(background_tasks, jobs)
    return report_detail(db, kind, target_id)


# ─────────────── flags from the automatic rules ───────────────
@router.get("/flags", response_model=FlagPage, summary="What the automatic rules noticed")
def list_flags(
    status_filter: Literal["open", "resolved", "all"] = Query(default="open", alias="status"),
    target_type: FlagTarget | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> FlagPage:
    query = select(ModerationFlag)
    if status_filter == "open":
        query = query.where(ModerationFlag.status == FlagStatus.open)
    elif status_filter == "resolved":
        query = query.where(ModerationFlag.status != FlagStatus.open)
    if target_type is not None:
        query = query.where(ModerationFlag.target_type == target_type)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    # What's already been taken down comes first: someone may be wrongly hidden.
    urgent = case((ModerationFlag.rule.in_(HOLD_RULES), 0), else_=1)
    rows = db.scalars(query.order_by(
        *([urgent] if status_filter == "open" else []), ModerationFlag.created_at.desc(),
        ModerationFlag.id.desc()).limit(limit).offset(offset))
    titles = _Titles(db)
    return FlagPage(items=[flag_out(f, titles) for f in rows], total=total)


@router.post("/flags/{flag_id}/resolve", response_model=FlagOut,
             summary="Uphold (act on the content) or dismiss a flag")
def resolve_flag(
    flag_id: int,
    payload: ResolveIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> FlagOut:
    """Upholding removes a review or a reply, switches off an offer, unpublishes a campaign
    or suspends a business. Dismissing puts back what was hidden or held (BR-26). A flag on
    an account only records the decision; use the
    account action to warn or suspend it."""
    flag = db.get(ModerationFlag, flag_id)
    if flag is None:
        raise _not_found("Flag")
    if flag.status != FlagStatus.open:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="This flag has already been resolved.")
    now = _now()
    uphold = payload.decision == "uphold"
    responsible = db.get(User, flag.user_id) if flag.user_id else None
    jobs: list = []
    business = db.get(BusinessProfile, flag.business_id) if flag.business_id else None
    try:
        if uphold:
            if flag.target_type == FlagTarget.review and (r := db.get(Review, flag.target_id)):
                jobs += ms.hide_review(db, admin, r, payload.reason, payload.note, now=now)
                jobs += _settle_reports(db, admin, "review", r.id, now)
            elif flag.target_type == FlagTarget.reply and (r := db.get(Review, flag.target_id)):
                jobs += ms.remove_reply(db, admin, r, payload.reason, payload.note, now=now)
            elif flag.target_type == FlagTarget.offer and (o := db.get(Offer, flag.target_id)):
                jobs += ms.deactivate_offer(db, admin, o, payload.reason, payload.note, now=now)
            elif flag.target_type == FlagTarget.campaign and (
                    c := db.get(Campaign, flag.target_id)):
                jobs += ms.unpublish_campaign(db, admin, c, payload.reason, payload.note,
                                              now=now)
            elif flag.rule in NEW_RULES and business is not None:
                jobs += ms.set_new(db, admin, business, allowed=False, note=payload.note,
                                   now=now)
            elif flag.target_type == FlagTarget.business and business is not None:
                jobs += ms.suspend_business(db, admin, business, payload.reason, payload.note,
                                            now=now)
                jobs += _settle_reports(db, admin, "business", business.id, now)
        jobs += _account_jobs(db, admin, payload, responsible,
                              [responsible] if responsible else [])
    except ms.ModerationError as exc:
        raise _refused(exc) from None
    flag.status = FlagStatus.actioned if uphold else FlagStatus.dismissed
    flag.resolved_at, flag.resolved_by_id = now, admin.id
    db.flush()
    if uphold and flag.target_type in (FlagTarget.review, FlagTarget.reply,
                                       FlagTarget.business) and flag.rule not in NEW_RULES:
        _settle_flags(db, admin, flag.target_type, flag.target_id, now, except_id=flag.id)
    if not uphold:
        ms.log_action(db, admin=admin, action=ActionKind.dismiss_flag, target_type="flag",
                      target_id=flag.id, subject_user_id=flag.user_id, reason=payload.reason,
                      note=f"{flag.detail}. {payload.note}".strip(), now=now)
        if flag.target_type == FlagTarget.review and (r := db.get(Review, flag.target_id)):
            jobs += hold.sync_review(db, r, now=now)
        elif flag.target_type == FlagTarget.reply and (r := db.get(Review, flag.target_id)):
            jobs += hold.sync_reply(db, r, now=now)
        if business is not None:
            ms.give_back_new(db, business, flag)
            jobs += hold.sync_business(db, business, now=now)
            jobs += vs.refresh(db, business, now=now)
    db.commit()
    _run(background_tasks, jobs)
    return flag_out(flag, _Titles(db))


# ─────────────── trust and safety (Module 8 at 100%) ───────────────
def ring_out(db: Session, ring: ring_service.Ring) -> RingOut:
    reviews = list(db.scalars(select(Review).where(Review.id.in_(ring.reviews))
                              .options(joinedload(Review.business))
                              .order_by(Review.created_at.desc())))
    return RingOut(
        id=ring.id, praise=ring.praise,
        accounts=[person_out(u) for u in db.scalars(
            select(User).where(User.id.in_(ring.accounts)).order_by(User.id))],
        businesses=[business_brief(b) for b in db.scalars(
            select(BusinessProfile).options(*_admin_list_options())
            .where(BusinessProfile.id.in_(ring.businesses))).unique()],
        reviews=[RingReview(id=r.id, author=r.author.full_name, business=r.business.name,
                            rating=r.rating, comment=r.comment, created_at=r.created_at)
                 for r in reviews],
    )


def _ring_page(db: Session) -> RingPage:
    return RingPage(items=[ring_out(db, r) for r in ring_service.rings(db)])


def _ring(db: Session, ring_id: str) -> ring_service.Ring:
    ring = ring_service.get(db, ring_id)
    if ring is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="This group has changed or was already dealt with.")
    return ring


@router.get("/rings", response_model=RingPage, summary="Groups of accounts reviewing together")
def list_rings(db: Session = Depends(get_db)) -> RingPage:
    return _ring_page(db)


@router.post("/rings/{ring_id}/remove", response_model=RingPage,
             summary="Remove every review of a ring")
def remove_ring(
    ring_id: str,
    payload: NoteIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> RingPage:
    """The businesses' pages say for 30 days that reviews were removed. Their owners
    aren't punished, since a rival could have bought the reviews."""
    jobs = ring_service.remove(db, admin, _ring(db, ring_id), note=payload.note)
    db.commit()
    _run(background_tasks, jobs)
    return _ring_page(db)


@router.post("/rings/{ring_id}/dismiss", response_model=RingPage, summary="It isn't a ring")
def dismiss_ring(
    ring_id: str,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> RingPage:
    ring_service.dismiss(db, admin, _ring(db, ring_id))
    db.commit()
    return _ring_page(db)


@router.get("/trust-metrics", response_model=TrustMetricsOut,
            summary="How well moderation is doing")
def trust_numbers(days: int = Query(default=trust_metrics.DAYS, ge=1, le=90),
                  db: Session = Depends(get_db)) -> TrustMetricsOut:
    return trust_metrics.build(db, days=days)


# ─────────────── users ───────────────
UserFilter = Literal["all", "active", "suspended", "banned"]


def _user_counts(db: Session, user: User) -> dict:
    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    own_reviews = select(Review.id).where(Review.user_id == user.id)
    own_businesses = select(BusinessProfile.id).where(BusinessProfile.owner_id == user.id)
    return dict(
        businesses=count(BusinessProfile, BusinessProfile.owner_id == user.id),
        reviews=count(Review, Review.user_id == user.id, Review.deleted_at.is_(None)),
        reports_against=count(ReviewReport, ReviewReport.review_id.in_(own_reviews),
                              ReviewReport.status == ReportStatus.open)
        + count(BusinessReport, BusinessReport.business_id.in_(own_businesses),
                BusinessReport.status == BusinessReportStatus.open),
        open_flags=count(ModerationFlag, ModerationFlag.user_id == user.id,
                         ModerationFlag.status == FlagStatus.open),
        warnings=count(ModerationAction, ModerationAction.subject_user_id == user.id,
                       ModerationAction.action == ActionKind.warn_user),
    )


def user_row(db: Session, user: User) -> AdminUserRow:
    return AdminUserRow(**person_out(user).model_dump(), **_user_counts(db, user))


def user_rows(db: Session, users: list[User]) -> list[AdminUserRow]:
    """Rows for a page of accounts: every count comes from one grouped query for the
    whole page (the per-row version took minutes against a remote database)."""
    if not users:
        return []
    ids = [u.id for u in users]
    businesses = _grouped(db, BusinessProfile.owner_id, BusinessProfile.owner_id.in_(ids))
    reviews = _grouped(db, Review.user_id, Review.user_id.in_(ids), Review.deleted_at.is_(None))
    review_reports = dict(db.execute(
        select(Review.user_id, func.count(ReviewReport.id))
        .join(Review, Review.id == ReviewReport.review_id)
        .where(Review.user_id.in_(ids), ReviewReport.status == ReportStatus.open)
        .group_by(Review.user_id)).all())
    business_reports = dict(db.execute(
        select(BusinessProfile.owner_id, func.count(BusinessReport.id))
        .join(BusinessProfile, BusinessProfile.id == BusinessReport.business_id)
        .where(BusinessProfile.owner_id.in_(ids),
               BusinessReport.status == BusinessReportStatus.open)
        .group_by(BusinessProfile.owner_id)).all())
    flags = _grouped(db, ModerationFlag.user_id, ModerationFlag.user_id.in_(ids),
                     ModerationFlag.status == FlagStatus.open)
    warnings = _grouped(db, ModerationAction.subject_user_id,
                        ModerationAction.subject_user_id.in_(ids),
                        ModerationAction.action == ActionKind.warn_user)
    return [
        AdminUserRow(
            **person_out(u).model_dump(),
            businesses=businesses.get(u.id, 0), reviews=reviews.get(u.id, 0),
            reports_against=review_reports.get(u.id, 0) + business_reports.get(u.id, 0),
            open_flags=flags.get(u.id, 0), warnings=warnings.get(u.id, 0),
        )
        for u in users
    ]


@router.get("/users", response_model=UserPage, summary="Find accounts")
def list_users(
    q: str = Query(default="", max_length=100),
    status_filter: UserFilter = Query(default="all", alias="status"),
    role: UserRole | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> UserPage:
    now = _now()
    query = select(User)
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.where(or_(User.full_name.ilike(term), User.email.ilike(term)))
    if role is not None:
        query = query.where(User.role == role)
    if status_filter == "banned":
        query = query.where(User.is_banned.is_(True))
    elif status_filter == "suspended":
        query = query.where(User.is_banned.is_(False), User.suspended_until > now)
    elif status_filter == "active":
        query = query.where(User.is_banned.is_(False),
                            or_(User.suspended_until.is_(None), User.suspended_until <= now))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = list(db.scalars(query.order_by(User.created_at.desc(), User.id.desc())
                           .limit(limit).offset(offset)))
    return UserPage(items=user_rows(db, rows), total=total)


def user_detail(db: Session, user: User) -> AdminUserDetail:
    titles = _Titles(db)
    history = db.scalars(select(ModerationAction).where(
        ModerationAction.subject_user_id == user.id,
    ).order_by(ModerationAction.created_at.desc(), ModerationAction.id.desc()).limit(50))
    flags = db.scalars(select(ModerationFlag).where(ModerationFlag.user_id == user.id)
                       .order_by(ModerationFlag.created_at.desc()).limit(50))
    removed = db.scalar(select(func.count(Review.id)).where(
        Review.user_id == user.id, Review.deleted_at.is_(None),
        Review.is_approved.is_(False))) or 0
    return AdminUserDetail(
        **user_row(db, user).model_dump(), phone=user.phone, removed_reviews=removed,
        owned=[business_brief(b) for b in user.businesses],
        flags=[flag_out(f, titles) for f in flags],
        history=[action_out(a, titles) for a in history],
    )


def _user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise _not_found("Account")
    return user


@router.get("/users/{user_id}", response_model=AdminUserDetail)
def get_user(user_id: int, db: Session = Depends(get_db)) -> AdminUserDetail:
    return user_detail(db, _user(db, user_id))


@router.post("/users/{user_id}/action", response_model=AdminUserDetail,
             summary="Warn, suspend, ban, or lift a suspension or ban")
def act_on_user(
    user_id: int,
    payload: UserActionIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminUserDetail:
    user = _user(db, user_id)
    try:
        jobs = ms.act_on_user(db, admin, user, payload.action, payload.reason, payload.note,
                              days=payload.days, hide_reviews=payload.hide_reviews)
    except ms.ModerationError as exc:
        raise _refused(exc) from None
    db.commit()
    db.refresh(user)
    _run(background_tasks, jobs)
    return user_detail(db, user)


# ─────────────── activity (the audit log) ───────────────
@router.get("/actions", response_model=ActionPage, summary="The audit log, newest first")
def list_actions(
    target_type: str | None = Query(default=None, max_length=16),
    target_id: int | None = None,
    subject_user_id: int | None = None,
    automatic: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ActionPage:
    query = select(ModerationAction)
    if target_type:
        query = query.where(ModerationAction.target_type == target_type)
    if target_id is not None:
        query = query.where(ModerationAction.target_id == target_id)
    if subject_user_id is not None:
        query = query.where(ModerationAction.subject_user_id == subject_user_id)
    if automatic is not None:
        query = query.where(ModerationAction.admin_id.is_(None) if automatic
                            else ModerationAction.admin_id.is_not(None))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(ModerationAction.created_at.desc(),
                                     ModerationAction.id.desc()).limit(limit).offset(offset))
    titles = _Titles(db)
    return ActionPage(items=[action_out(a, titles) for a in rows], total=total)
