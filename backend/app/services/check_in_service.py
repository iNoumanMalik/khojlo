"""Module 8 R2: check-ins as proof of a visit, and what visitors confirm (FR-35, SEC-12).

The visitor taps "I'm here" at the shop. Their position is compared with the shop's pin and
then thrown away: nothing here stores it, logs it or puts it in an error message.

It makes a fake visit take effort; it doesn't make one impossible, since a modified app can
send any position it likes. That's why a Visited review counts 1.5 times, not ten.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.business import BusinessProfile
from app.models.check_in import CheckIn
from app.models.moderation import FlagLabel, FlagTarget
from app.models.review import Review
from app.models.user import User
from app.services import review_service as rs
from app.services import trust_service as ts
from app.services.business_service import distance_km
from app.services.hours import to_local
from app.services.moderation_rules import Hit, sync_flags
from app.services.moderation_service import aware, now_utc

MAX_DISTANCE_KM = 0.15
# An owner can nudge the pin this far. Further, and earlier visits were to somewhere else.
PIN_NUDGE_KM = 0.3
MAX_ACCURACY_M = 100
DAILY_LIMIT = 10
# Two check-ins further apart than anyone could travel in the time don't count. Measured
# between the shops' own pins.
TRAVEL_KMH = 120
TRAVEL_FREE_KM = 2

VISITED_FOR = timedelta(days=30)  # a review written this soon after is "Visited"
ANSWER_WITHIN = timedelta(days=7)
CONFIRM_WINDOW = timedelta(days=60)
CONFIRM_VISITORS = 2
CONFIRM_TRUST = 0.4  # about a week-old account with a verified email
RETENTION = timedelta(days=90)

CLOSED_RULE = "visitors_closed"
DETAILS = ("hours", "prices", "location")


class CheckInRefused(ValueError):
    """Why it didn't work, in words for the visitor."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def _today(now: datetime) -> date:
    return to_local(now).date()


def _on_day(db: Session, user_id: int, business_id: int, day: date) -> CheckIn | None:
    return db.scalar(select(CheckIn).where(
        CheckIn.user_id == user_id, CheckIn.business_id == business_id, CheckIn.day == day))


# ─────────────── "I'm here" ───────────────
def check_in(db: Session, user: User, b: BusinessProfile, *, latitude: float, longitude: float,
             accuracy_m: float, is_mocked: bool = False, now: datetime | None = None
             ) -> CheckIn:
    """Record a visit, or raise `CheckInRefused`. A second tap on the same day returns the
    first one."""
    now = now or now_utc()
    day = _today(now)
    if b.owner_id == user.id:
        raise CheckInRefused("This is your own business, so you can’t check in here.", 403)
    existing = _on_day(db, user.id, b.id, day)
    if existing is not None:
        return existing
    if b.latitude is None or b.longitude is None:
        raise CheckInRefused(f"{b.name} hasn’t set its place on the map yet, so you can’t "
                             "check in here.")
    if is_mocked:
        raise CheckInRefused("Your phone is using a made-up location. Turn off the app that "
                             "does that, then try again.")
    if not 0 < accuracy_m <= MAX_ACCURACY_M:
        raise CheckInRefused("Your phone isn’t sure where you are. Step outside or wait a "
                             "moment, then try again.")
    if distance_km(latitude, longitude, b.latitude, b.longitude) > MAX_DISTANCE_KM:
        raise CheckInRefused(f"You don’t seem to be at {b.name}. Try again when you’re there.")
    count = db.scalar(select(func.count(CheckIn.id)).where(
        CheckIn.user_id == user.id, CheckIn.day == day)) or 0
    if count >= DAILY_LIMIT:
        raise CheckInRefused(f"You can check in at up to {DAILY_LIMIT} places a day.", 429)
    _check_travel(db, user, b, now)

    row = CheckIn(user_id=user.id, business_id=b.id, day=day, created_at=now)
    business_id = b.id
    db.add(row)
    try:
        db.commit()
    except IntegrityError:  # a double tap: both requests got this far
        db.rollback()
        row = _on_day(db, user.id, business_id, day)
        if row is None:  # the business or the account was deleted meanwhile
            raise CheckInRefused("Please try again.") from None
    return row


def _check_travel(db: Session, user: User, b: BusinessProfile, now: datetime) -> None:
    last = db.execute(
        select(CheckIn.created_at, BusinessProfile.latitude, BusinessProfile.longitude)
        .join(BusinessProfile, BusinessProfile.id == CheckIn.business_id)
        .where(CheckIn.user_id == user.id, CheckIn.business_id != b.id)
        .order_by(CheckIn.created_at.desc()).limit(1)).first()
    if last is None or last.latitude is None or last.longitude is None:
        return
    hours = max(0.0, (now - aware(last.created_at)) / timedelta(hours=1))
    apart = distance_km(last.latitude, last.longitude, b.latitude, b.longitude)
    if apart > TRAVEL_FREE_KM + TRAVEL_KMH * hours:
        raise CheckInRefused("You checked in somewhere far from here a little while ago. "
                             "Please try again later.")


def has_visited(db: Session, business_id: int, user_id: int, *, now: datetime | None = None
                ) -> bool:
    """Whether a review written now is a Visited one."""
    now = now or now_utc()
    return db.scalar(select(CheckIn.id).where(
        CheckIn.business_id == business_id, CheckIn.user_id == user_id,
        CheckIn.created_at >= now - VISITED_FOR).limit(1)) is not None


# ─────────────── "Was everything on the page right?" ───────────────
def answer(db: Session, row: CheckIn, b: BusinessProfile, wrong: set[str], *,
           now: datetime | None = None) -> None:
    """Store what the visitor said was wrong (nothing: it was all right). The caller commits."""
    now = now or now_utc()
    if now - aware(row.created_at) > ANSWER_WITHIN:
        raise CheckInRefused("That visit was too long ago to tell us about.")
    row.answered_at = now
    row.closed = "closed" in wrong
    # Someone who found it closed for good can't tell about the rest.
    row.hours_ok, row.prices_ok, row.location_ok = (
        (None, None, None) if row.closed else tuple(d not in wrong for d in DETAILS))
    db.flush()
    _flag_if_closed(db, b, now)


def forget_answers(db: Session, b: BusinessProfile, *details: str) -> None:
    """The owner changed these details, so what visitors said about them is out of date."""
    if details:
        db.execute(update(CheckIn).where(CheckIn.business_id == b.id)
                   .values({f"{d}_ok": None for d in details})
                   .execution_options(synchronize_session=False))


def pin_moved(db: Session, b: BusinessProfile, latitude: float | None, longitude: float | None
              ) -> None:
    """The owner may have moved the pin from here. Far away, earlier visits don't prove
    anything about this place any more, or an owner could move it to a friend's house, let
    them check in, and move it back. Measured from where visits started counting, so small
    steps don't add up."""
    if (b.latitude, b.longitude) == (latitude, longitude):
        return
    if b.visits_latitude is None:
        if latitude is None or longitude is None:
            return  # it had no pin, so nobody has checked in
        b.visits_latitude, b.visits_longitude = latitude, longitude
    if b.latitude is None or b.longitude is None or distance_km(
            b.visits_latitude, b.visits_longitude, b.latitude, b.longitude) <= PIN_NUDGE_KM:
        return
    b.visits_latitude, b.visits_longitude = b.latitude, b.longitude
    db.execute(delete(CheckIn).where(CheckIn.business_id == b.id)
               .execution_options(synchronize_session=False))
    unproven = db.execute(update(Review).where(
        Review.business_id == b.id, Review.visited.is_(True)).values(visited=False)
        .execution_options(synchronize_session=False))
    if unproven.rowcount:
        rs.refresh_rating(db, b)


def _latest_answers(rows: list[CheckIn]) -> list[CheckIn]:
    """Each visitor's last answer: one person can't confirm something twice."""
    latest: dict[int, CheckIn] = {}
    for row in rows:
        if row.answered_at is not None and (
                row.user_id not in latest
                or aware(row.answered_at) > aware(latest[row.user_id].answered_at)):
            latest[row.user_id] = row
    return list(latest.values())


def _trusted(db: Session, rows: list[CheckIn], now: datetime) -> list[CheckIn]:
    trust = ts.account_trust(db, {r.user_id for r in rows}, now)
    return [r for r in rows if trust.get(r.user_id, 0.0) >= CONFIRM_TRUST]


def _flag_if_closed(db: Session, b: BusinessProfile, now: datetime) -> None:
    answers = _trusted(db, _latest_answers(list(db.scalars(select(CheckIn).where(
        CheckIn.business_id == b.id, CheckIn.answered_at.is_not(None),
        CheckIn.created_at >= now - CONFIRM_WINDOW)))), now)
    said = [r for r in answers if r.closed]
    hits = []
    if len(said) >= CONFIRM_VISITORS and len(said) > len(answers) - len(said):
        last = to_local(max(aware(r.answered_at) for r in said))
        # The excerpt is what an admin dismisses, so one more visitor saying it asks again.
        hits = [Hit(CLOSED_RULE, FlagLabel.closed, "Visitors say it has closed for good",
                    f"{len(said)} visitors, last on {last:%d %b %Y}")]
    sync_flags(db, target_type=FlagTarget.business, target_id=b.id, hits=hits,
               rules_checked=[CLOSED_RULE], business_id=b.id, user_id=b.owner_id, now=now)


@dataclass
class VisitorView:
    """What check-ins add to a business page."""

    today: CheckIn | None = None  # the viewer's own
    confirmed: list[str] = field(default_factory=list)  # of DETAILS
    last_open: date | None = None


def visitor_view(db: Session, b: BusinessProfile, viewer: User | None, *,
                 now: datetime | None = None) -> VisitorView:
    """In one query, plus two for the visitors' trust when there are enough answers."""
    now = now or now_utc()
    day = _today(now)
    wanted = CheckIn.answered_at.is_not(None)
    if viewer is not None:
        wanted = or_(wanted, (CheckIn.user_id == viewer.id) & (CheckIn.day == day))
    rows = list(db.scalars(select(CheckIn).where(
        CheckIn.business_id == b.id, CheckIn.created_at >= now - CONFIRM_WINDOW, wanted)))
    out = VisitorView()
    if viewer is not None:
        out.today = next((r for r in rows if r.user_id == viewer.id and r.day == day), None)
    answers = _latest_answers(rows)
    if len(answers) < CONFIRM_VISITORS:
        return out
    answers = _trusted(db, answers, now)
    listed = {"hours": bool(b.hours), "location": b.latitude is not None,
              "prices": b.price_min is not None or b.price_max is not None}
    for detail in DETAILS:
        said = [getattr(r, f"{detail}_ok") for r in answers]
        yes = said.count(True)
        if listed[detail] and yes >= CONFIRM_VISITORS and yes > said.count(False):
            out.confirmed.append(detail)
    is_open = [r for r in answers if not r.closed]
    if len(is_open) >= CONFIRM_VISITORS and len(is_open) > len(answers) - len(is_open):
        out.last_open = max(r.day for r in is_open)
    return out


def purge_old(db: Session, now: datetime | None = None) -> int:
    """Forget visits older than 90 days (SEC-12). A review stays "Visited"."""
    result = db.execute(delete(CheckIn).where(
        CheckIn.created_at < (now or now_utc()) - RETENTION))
    db.commit()
    return result.rowcount or 0
