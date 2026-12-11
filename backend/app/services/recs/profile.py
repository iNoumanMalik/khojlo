"""A user's taste, built from everything they did (Module 10, SRS FR-22).

Each action adds points to the business and to its category. Points fade with a 14-day
half-life, so what someone did this week counts more than last month. Interests picked in
the profile never fade. The point table is the documented one in
`docs/development_roadmap/module10_personalization_plan.md`.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, literal_column, or_, select, union_all
from sqlalchemy.orm import Session, joinedload

from app.models.activity import EventKind, UserEvent
from app.models.business import BusinessProfile, Category
from app.models.chat import Conversation
from app.models.check_in import CheckIn
from app.models.engagement import BusinessView, SavedBusiness, SavedList
from app.models.moderation import BusinessReport
from app.models.review import Review
from app.models.search import SearchQuery
from app.models.user import User
from app.services.search.text import fold

HALF_LIFE_DAYS = 14
LOOKBACK = timedelta(days=90)
DWELL_MIN_SECONDS = 15
MAX_VIEW_POINTS = 3  # many views of one place still count as a mild interest
IMPRESSION_WINDOW = timedelta(days=7)

# action → (points for the business, points for its category)
POINTS: dict[str, tuple[float, float]] = {
    "interest": (0, 3),
    "save": (5, 3),
    "visit": (5, 3),  # checked in at the shop (Module 8 R2)
    "review_good": (5, 3),
    "review_bad": (-3, -1),
    "chat": (4, 2),
    "call": (4, 2),
    "directions": (4, 2),
    "share": (3, 1.5),
    "dwell": (2, 1),
    "view": (1, 0.5),
    "search": (0, 1),
    "less_category": (0, -4),
}

# How much each action counts towards "we know this user" (cold start → personal).
CONFIDENCE_UNITS = {"save": 1, "visit": 1, "review_good": 1, "review_bad": 1, "chat": 1, "call": 1,
                    "directions": 1, "share": 1, "dwell": 0.5, "view": 0.25, "search": 0.25}
CONFIDENT_AT = 10

# Actions strong enough to name in a reason ("Because you saved …"), strongest first.
ANCHOR_ORDER = ["save", "review_good", "visit", "chat", "call", "directions", "share", "dwell",
                "view"]


@dataclass
class Action:
    kind: str
    at: datetime | None
    business_id: int | None = None
    category: str | None = None


@dataclass
class TasteProfile:
    user_id: int | None = None
    personalized: bool = False
    business: dict[int, float] = field(default_factory=dict)
    category: dict[str, float] = field(default_factory=dict)
    price: dict[str, float] = field(default_factory=dict)
    interests: set[str] = field(default_factory=set)
    # business → the strongest thing the user did with it (for reasons and co-visitation)
    engaged: dict[int, str] = field(default_factory=dict)
    # Already theirs: saved, reviewed, visited, messaged or owned. Discovery rows skip these.
    yours: set[int] = field(default_factory=set)
    hidden: set[int] = field(default_factory=set)
    fewer: set[str] = field(default_factory=set)
    # Shown in the last 7 days without a tap or view since → fatigue.
    impressions: Counter = field(default_factory=Counter)
    touched_recently: set[int] = field(default_factory=set)
    latest_save: int | None = None
    confidence: float = 0.0

    def top_categories(self, n: int = 2) -> list[str]:
        ranked = sorted((c for c, v in self.category.items() if v > 0),
                        key=lambda c: -self.category[c])
        return ranked[:n]

    def excluded(self, business_id: int) -> bool:
        """Never recommend: hidden by the user, or already theirs."""
        return business_id in self.hidden or business_id in self.yours


def as_utc(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:  # SQLite returns naive UTC datetimes
        return value.replace(tzinfo=timezone.utc)
    return value


def decay(at: datetime | None, now: datetime) -> float:
    """1.0 now, 0.5 after 14 days, 0.25 after 28..."""
    at = as_utc(at)
    if at is None:
        return 1.0
    age_days = max(0.0, (now - at).total_seconds() / 86400)
    return 0.5 ** (age_days / HALF_LIFE_DAYS)


def search_categories(query: str, filters: Mapping | None,
                      categories: Iterable[Category]) -> set[str]:
    """Which categories a search was about: its category filter, or words in the query."""
    chosen = set((filters or {}).get("category") or [])
    if chosen:
        return {str(c) for c in chosen}
    text = f" {fold(query)} "
    found = set()
    for c in categories:
        terms = {c.slug.replace("-", " "), *(fold(w) for w in fold(c.name).replace("&", " ").split())}
        terms |= {fold(k).strip() for k in (c.keywords or "").split(",")}
        if any(len(t) >= 3 and f" {t}" in text for t in terms if t):
            found.add(c.slug)
    return found


def build_profile(actions: Iterable[Action], catalogue: Mapping[int, BusinessProfile],
                  now: datetime, *, user_id: int | None = None,
                  interests: Iterable[str] = ()) -> TasteProfile:
    """Pure maths over a list of actions, so the evaluation can reuse it without a database."""
    p = TasteProfile(user_id=user_id, personalized=True)
    business: dict[int, float] = defaultdict(float)
    category: dict[str, float] = defaultdict(float)
    price: dict[str, float] = defaultdict(float)
    view_points: dict[int, float] = defaultdict(float)
    units = 0.0
    latest_save_at = None

    for slug in interests:
        p.interests.add(slug)
        category[slug] += POINTS["interest"][1]

    for a in actions:
        b = catalogue.get(a.business_id) if a.business_id is not None else None
        if a.business_id is not None and b is None:
            continue  # unlisted now
        w = decay(a.at, now)
        on_business, on_category = POINTS[a.kind]
        if a.kind == "view":
            # Cap the business points from views, and the category's with them.
            room = max(0.0, MAX_VIEW_POINTS - view_points[a.business_id])
            w = min(w, room)
            view_points[a.business_id] += w
        if b is not None:
            business[b.id] += on_business * w
            if b.category is not None:
                category[b.category.slug] += on_category * w
            if on_business > 0:
                price[b.price_level] += on_business * w
                current = p.engaged.get(b.id)
                if current is None or ANCHOR_ORDER.index(a.kind) < ANCHOR_ORDER.index(current):
                    p.engaged[b.id] = a.kind
            if a.kind in ("save", "review_good", "review_bad", "visit", "chat"):
                p.yours.add(b.id)
            if a.kind == "save" and (latest_save_at is None
                                     or (as_utc(a.at) or now) > latest_save_at):
                latest_save_at = as_utc(a.at) or now
                p.latest_save = b.id
        elif a.category:
            category[a.category] += on_category * w
            if a.kind == "less_category":
                p.fewer.add(a.category)
        units += CONFIDENCE_UNITS.get(a.kind, 0)

    p.business = dict(business)
    p.category = dict(category)
    p.price = dict(price)
    p.confidence = min(1.0, units / CONFIDENT_AT)
    return p


@dataclass
class Signals:
    """Everything stored about one user that the feed uses."""

    actions: list[Action] = field(default_factory=list)
    hidden: set[int] = field(default_factory=set)  # "not interested", or reported
    impressions: Counter = field(default_factory=Counter)  # cards shown in the last week
    touched_recently: set[int] = field(default_factory=set)  # tapped or opened since


def load_signals(db: Session, user: User, now: datetime,
                 categories: Iterable[Category]) -> Signals:
    """Every stored signal for one user, in three queries: the database is remote, so each
    one costs a network round trip."""
    since, week = now - LOOKBACK, now - IMPRESSION_WINDOW
    out = Signals()
    none = literal_column("0")  # the last column: a review's stars, or how many cards shown
    for kind, business_id, at, number, _ in db.execute(union_all(
        select(literal_column("'save'"), SavedBusiness.business_id, SavedBusiness.created_at,
               none, SavedBusiness.id)
        .join(SavedList, SavedList.id == SavedBusiness.list_id)
        .where(SavedList.user_id == user.id),
        select(literal_column("'review'"), Review.business_id, Review.created_at, Review.rating,
               Review.id)
        .where(Review.user_id == user.id),
        select(literal_column("'chat'"), Conversation.business_id, Conversation.created_at,
               none, Conversation.id)
        .where(Conversation.customer_id == user.id),
        select(literal_column("'visit'"), CheckIn.business_id, CheckIn.created_at, none,
               CheckIn.id)
        .where(CheckIn.user_id == user.id, CheckIn.created_at >= since),
        select(literal_column("'view'"), BusinessView.business_id, BusinessView.created_at,
               none, BusinessView.id)
        .where(BusinessView.viewer_id == user.id, BusinessView.created_at >= since),
        select(literal_column("'report'"), BusinessReport.business_id,
               BusinessReport.created_at, none, BusinessReport.id)
        .where(BusinessReport.reporter_id == user.id),
        # Counted here: there are dozens per visit, too many to fetch one by one.
        select(literal_column("'impression'"), UserEvent.business_id,
               func.max(UserEvent.created_at), func.count(), none)
        .where(UserEvent.user_id == user.id, UserEvent.kind == EventKind.impression,
               UserEvent.created_at >= week)
        .group_by(UserEvent.business_id),
    ).order_by(literal_column("5"))):  # oldest first, so ties always fall the same way
        if kind == "impression":
            out.impressions[business_id] = number
            continue
        if kind == "report":
            out.hidden.add(business_id)
            continue
        if kind == "review":
            kind = "review_good" if number >= 4 else "review_bad" if number <= 2 else None
        elif kind == "view" and as_utc(at) >= week:
            out.touched_recently.add(business_id)
        if kind:
            out.actions.append(Action(kind, at, business_id))

    categories = list(categories)
    for query, filters, at in db.execute(
        select(SearchQuery.query, SearchQuery.filters, SearchQuery.created_at)
        .where(SearchQuery.user_id == user.id, SearchQuery.created_at >= since)
    ):
        for slug in search_categories(query, filters, categories):
            out.actions.append(Action("search", at, category=slug))

    for kind, business_id, slug, value, at in db.execute(
        select(UserEvent.kind, UserEvent.business_id, UserEvent.category_slug,
               UserEvent.value, UserEvent.created_at)
        .where(UserEvent.user_id == user.id, or_(
            UserEvent.kind == EventKind.hide,  # however long ago
            and_(UserEvent.created_at >= week, UserEvent.kind == EventKind.tap),
            and_(UserEvent.created_at >= since,
                 UserEvent.kind.in_([EventKind.call, EventKind.directions, EventKind.share,
                                     EventKind.dwell, EventKind.less_category]))))
    ):
        if kind == EventKind.hide:
            out.hidden.add(business_id)
        elif kind == EventKind.tap:
            out.touched_recently.add(business_id)
        elif kind != EventKind.dwell or (value or 0) >= DWELL_MIN_SECONDS:
            out.actions.append(Action(kind.value, at, business_id, slug))
    return out


def load_profile(db: Session, user: User | None, now: datetime,
                 catalogue: Mapping[int, BusinessProfile],
                 categories: Iterable[Category]) -> TasteProfile:
    """The profile the feed ranks with. Signed out: empty. Switch off: only the user's own
    choices (hidden places, "show fewer", their own businesses) are respected."""
    if user is None:
        return TasteProfile()
    if user.personalized_feed:
        signals = load_signals(db, user, now, categories)
        profile = build_profile(signals.actions, catalogue, now,
                                user_id=user.id, interests=user.interests or [])
        profile.hidden |= signals.hidden
        profile.impressions = signals.impressions
        profile.touched_recently |= signals.touched_recently
    else:
        profile = TasteProfile(user_id=user.id)
        for slug in db.scalars(select(UserEvent.category_slug).where(
                UserEvent.user_id == user.id, UserEvent.kind == EventKind.less_category)):
            profile.fewer.add(slug)
            profile.category[slug] = profile.category.get(slug, 0) + POINTS["less_category"][1]
        profile.hidden |= set(db.scalars(select(UserEvent.business_id).where(
            UserEvent.user_id == user.id, UserEvent.kind == EventKind.hide)))
        profile.hidden |= set(db.scalars(select(BusinessReport.business_id).where(
            BusinessReport.reporter_id == user.id)))

    profile.yours |= {b.id for b in catalogue.values() if b.owner_id == user.id}
    return profile


def category_taste(db: Session, user: User | None, now: datetime) -> dict[str, float]:
    """M4, search tie-break: how much the user likes each kind of place, scaled so the
    favourite is 1.0 ("show fewer" goes below 0). Empty when signed out or switched off,
    so search then ranks exactly as before."""
    if user is None or not user.personalized_feed:
        return {}
    catalogue = {b.id: b for b in db.scalars(
        select(BusinessProfile).options(joinedload(BusinessProfile.category))
        .where(BusinessProfile.is_published.is_(True)))}
    categories = list(db.scalars(select(Category)))
    profile = build_profile(load_signals(db, user, now, categories).actions, catalogue, now,
                            user_id=user.id, interests=user.interests or [])
    top = max((v for v in profile.category.values() if v > 0), default=0.0)
    if top <= 0:
        return {slug: -1.0 for slug, v in profile.category.items() if v < 0}
    return {slug: max(-1.0, v / top) for slug, v in profile.category.items() if v}
