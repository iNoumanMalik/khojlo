"""Module 8 — admin panel request and response bodies (SRS FR-14, FR-15, SEC-3)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.moderation import (
    ActionKind,
    FlagLabel,
    FlagStatus,
    FlagTarget,
    ModerationReason,
    VerificationStatus,
)
from app.models.user import UserRole
from app.schemas.media import PhotoOut
from app.schemas.moderation import CheckOut

AccountStatus = Literal["active", "suspended", "banned"]
ReportKind = Literal["review", "conversation", "business"]


# ─────────────── people and businesses ───────────────
class AdminPerson(BaseModel):
    id: int
    full_name: str
    email: str
    role: UserRole
    initials: str
    tone: str
    avatar: PhotoOut | None = None
    email_verified: bool
    status: AccountStatus
    suspended_until: datetime | None = None
    # A reason label, e.g. "Scam or fraud", while suspended or banned.
    suspension_reason: str | None = None
    created_at: datetime


class AdminBusinessBrief(BaseModel):
    id: int
    name: str
    tone: str
    cover: PhotoOut | None = None
    category_label: str | None = None
    address: str = ""
    owner_id: int
    owner_name: str
    verification_status: VerificationStatus
    is_verified: bool
    is_published: bool
    is_suspended: bool
    suspension_reason: str | None = None
    rating: float = 0
    review_count: int = 0
    created_at: datetime
    verified_at: datetime | None = None
    # Verified by the automatic checks rather than an admin (spot-check these).
    auto_verified: bool = False
    storefront: PhotoOut | None = None
    # Kept off Khojlo by the automatic checks until an admin looks (BR-26), and why.
    is_held: bool = False
    held_reason: str = ""


class AdminBusinessRow(AdminBusinessBrief):
    open_reports: int = 0
    open_flags: int = 0


class BusinessPage(BaseModel):
    items: list[AdminBusinessRow]
    total: int


# ─────────────── audit log and flags ───────────────
class ActionOut(BaseModel):
    id: int
    action: ActionKind
    # "Suspended a business"
    label: str
    # The admin's name, or "Automatic checks".
    by: str
    automatic: bool
    target_type: str
    target_id: int
    target_title: str | None = None
    subject_user_id: int | None = None
    subject_name: str | None = None
    reason: ModerationReason | None = None
    reason_label: str | None = None
    note: str = ""
    created_at: datetime


class ActionPage(BaseModel):
    items: list[ActionOut]
    total: int


class FlagOut(BaseModel):
    id: int
    target_type: FlagTarget
    target_id: int
    # "Review of Chai Khana", a business name, an offer title…
    target_title: str
    business_id: int | None = None
    user_id: int | None = None
    user_name: str | None = None
    rule: str
    label: FlagLabel
    detail: str
    excerpt: str = ""
    status: FlagStatus
    # Already off Khojlo while it waits for a decision (BR-26): hate, leaked details, or a
    # listing held as a brand look-alike. Dismissing the flag puts it back.
    taken_down: bool = False
    # What upholding does, when it isn't what it usually does for this target.
    uphold_label: str = ""
    created_at: datetime
    resolved_at: datetime | None = None


class FlagPage(BaseModel):
    items: list[FlagOut]
    total: int


# ─────────────── reports ───────────────
class ReportEntry(BaseModel):
    id: int
    reason: str
    reason_label: str
    note: str = ""
    reporter_id: int
    reporter_name: str
    status: str
    created_at: datetime


class ReportItem(BaseModel):
    """Everything reported about one review, conversation or business."""

    kind: ReportKind
    target_id: int
    title: str
    snippet: str = ""
    report_count: int
    # Reason label → how many reports gave it.
    reasons: dict[str, int]
    first_at: datetime
    latest_at: datetime
    open: bool
    business_id: int | None = None


class ReportPage(BaseModel):
    items: list[ReportItem]
    total: int


class AdminReview(BaseModel):
    id: int
    rating: int
    comment: str
    photos: list[PhotoOut] = Field(default_factory=list)
    created_at: datetime
    is_visible: bool
    author: AdminPerson
    business: AdminBusinessBrief


class AdminMessage(BaseModel):
    id: int
    side: Literal["customer", "business"]
    body: str
    photo: PhotoOut | None = None
    created_at: datetime


class AdminConversation(BaseModel):
    """Shown only because a participant reported it (decision 8, SEC-5 exception)."""

    id: int
    business: AdminBusinessBrief
    customer: AdminPerson
    owner: AdminPerson
    messages: list[AdminMessage]
    closed: bool
    blocked_by: str | None = None


class ReportDetail(BaseModel):
    kind: ReportKind
    target_id: int
    title: str
    open: bool
    reports: list[ReportEntry]
    review: AdminReview | None = None
    conversation: AdminConversation | None = None
    business: AdminBusinessBrief | None = None
    # Accounts an action could apply to, the most likely one first.
    accounts: list[AdminPerson] = Field(default_factory=list)
    # What upholding does, when it isn't what it usually does for this kind.
    uphold_label: str = ""
    flags: list[FlagOut] = Field(default_factory=list)
    history: list[ActionOut] = Field(default_factory=list)


class AccountActionIn(BaseModel):
    """An optional follow-up on the account behind the content."""

    account_action: Literal["none", "warn", "suspend", "ban"] = "none"
    # Required for conversations (either participant); defaults to the author or owner.
    account_user_id: int | None = None
    suspend_days: int = Field(default=7, ge=1, le=365)
    # With a ban: also hide every review the account wrote.
    hide_reviews: bool = False


class ResolveIn(AccountActionIn):
    """SDD Algorithm 10: uphold (remove the content) or dismiss (keep it)."""

    decision: Literal["uphold", "dismiss"]
    reason: ModerationReason = ModerationReason.other
    note: str = Field(default="", max_length=1000)


# ─────────────── business detail and actions ───────────────
class AdminBusinessDetail(AdminBusinessRow):
    description: str = ""
    tagline: str = ""
    phone: str | None = None
    photos: list[PhotoOut] = Field(default_factory=list)
    latitude: float | None = None
    longitude: float | None = None
    storefront_at: datetime | None = None
    verification_note: str = ""
    # The admin who verified it, or "Automatic checks".
    verified_by: str | None = None
    # The owner's message when they last asked for another look.
    owner_note: str | None = None
    checks: list[CheckOut] = Field(default_factory=list)
    owner: AdminPerson
    # ── Module 8 R2: honest "New" ──
    is_new: bool = False
    opened_on: date | None = None
    is_branch: bool = False
    # Set: "New" was taken away, by an admin or because it looks like a removed listing.
    new_revoked_at: datetime | None = None
    flags: list[FlagOut] = Field(default_factory=list)
    reports: list[ReportEntry] = Field(default_factory=list)
    history: list[ActionOut] = Field(default_factory=list)


class VerificationDecisionIn(BaseModel):
    decision: Literal["approve", "reject", "request_info", "revoke"]
    # Required unless approving: the owner sees it.
    note: str = Field(default="", max_length=500)


class NewIn(BaseModel):
    """Whether it may show "New" (Module 8 R2)."""

    allowed: bool
    note: str = Field(default="", max_length=1000)


class SuspendIn(BaseModel):
    reason: ModerationReason
    note: str = Field(default="", max_length=1000)


class NoteIn(BaseModel):
    note: str = Field(default="", max_length=1000)


# ─────────────── users ───────────────
class AdminUserRow(AdminPerson):
    businesses: int = 0
    reviews: int = 0
    # Open reports about their reviews and businesses.
    reports_against: int = 0
    open_flags: int = 0
    warnings: int = 0


class UserPage(BaseModel):
    items: list[AdminUserRow]
    total: int


class AdminUserDetail(AdminUserRow):
    phone: str | None = None
    removed_reviews: int = 0
    owned: list[AdminBusinessBrief] = Field(default_factory=list)
    flags: list[FlagOut] = Field(default_factory=list)
    history: list[ActionOut] = Field(default_factory=list)


class UserActionIn(BaseModel):
    action: Literal["warn", "suspend", "ban", "lift"]
    reason: ModerationReason = ModerationReason.other
    note: str = Field(default="", max_length=1000)
    days: int = Field(default=7, ge=1, le=365)
    hide_reviews: bool = False


# ─────────────── overview ───────────────
class DayCount(BaseModel):
    day: date
    # "Mon"
    label: str
    users: int = 0
    businesses: int = 0
    reports: int = 0
    flags: int = 0


# ─────────────── trust and safety (Module 8 at 100%) ───────────────
class RingReview(BaseModel):
    id: int
    author: str
    business: str
    rating: int
    comment: str
    created_at: datetime


class RingOut(BaseModel):
    """Accounts that review the same businesses together (ring_service.py)."""

    id: str
    # True: 4-5★ for all of them. False: 1-2★.
    praise: bool
    accounts: list[AdminPerson]
    businesses: list[AdminBusinessBrief]
    reviews: list[RingReview]


class RingPage(BaseModel):
    items: list[RingOut]


class RuleTestOut(BaseModel):
    """The red-team test: the rules at the 60% evaluation against today's. All 0..1."""

    cases: int
    caught_before: float
    caught: float
    false_alarms: float
    # The fairer half: wordings the rules were never tuned to.
    fresh_cases: int
    fresh_caught_before: float
    fresh_caught: float
    fresh_false_alarms: float


class TrustMetricsOut(BaseModel):
    """trust_metrics.py says what each number means. Shares are 0..1, None without data."""

    days: int
    views: int
    removed: int
    prevalence: float | None = None
    found_first: float | None = None
    seen_before_removal: float | None = None
    new_listings: int
    honest_held: int
    honest_held_share: float | None = None
    held_now: int
    hidden_now: int
    rings_now: int
    rule_test: RuleTestOut | None = None


class FeedRowStats(BaseModel):
    key: str  # for_you, because_you_saved, new_near_you, trending, nearby, more_for_you, featured
    title: str
    shown: int  # impressions: cards of this row shown to signed-in users
    opened: int  # taps on those cards
    rate: float  # opened / shown, 0..1


class FeedStatsOut(BaseModel):
    """Module 10 (M4): how the personalised Home feed is used, as counts only (SEC-11)."""
    days: int
    rows: list[FeedRowStats]
    users_on: int  # accounts with the personalised feed on
    users_off: int
    hidden: int  # "Not interested" in the period
    show_fewer: int


class OverviewOut(BaseModel):
    pending_review: int
    needs_info: int
    open_reports: int
    open_review_reports: int
    open_conversation_reports: int
    open_business_reports: int
    open_flags: int
    suspended_accounts: int
    banned_accounts: int
    suspended_businesses: int
    held_businesses: int = 0
    users_total: int
    businesses_total: int
    verified_total: int
    new_users_today: int
    new_businesses_today: int
    reviews_today: int
    messages_today: int
    auto_verified_week: int
    daily: list[DayCount]
    recent: list[ActionOut]
