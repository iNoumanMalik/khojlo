"""Module 8 R2: remembering listings that were deleted or suspended (SEC-13), so deleting a
bad listing and adding it again doesn't start it off clean.

A new listing that looks like one of them, by its phone number or by a similar name close
by, isn't "New". If the old one was suspended it's also held for an admin (BR-26), as is
anything else its owner adds. All through the flags in `moderation_rules.check_business`.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Literal

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.business import BusinessProfile
from app.models.moderation import (
    BusinessReport,
    BusinessReportReason,
    BusinessReportStatus,
    FlagStatus,
    ModerationFlag,
)
from app.models.tombstone import Tombstone, TombstoneReason
from app.services.text_normalize import words

KEPT_FOR = timedelta(days=365)
# 200 m, plus what rounding the pin can add.
NEAR_KM = 0.3
_NEAR_DEGREES = 0.005  # wider than that at Pakistan's latitudes: narrows the query only
SIMILAR = 0.85
# A listing deleted this soon, with no reviews, is a mistake being fixed.
MISTAKE = timedelta(hours=24)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)  # SQLite's are naive


def hash_phone(phone: str | None) -> str | None:
    """A keyed hash of the last 10 digits, the same however the number is written. The key
    makes it useless to anyone who only has the database."""
    digits = re.sub(r"\D", "", phone or "")[-10:]
    if len(digits) < 10:
        return None
    key = settings.TRUST_HASH_KEY or settings.SECRET_KEY
    return hmac.new(key.encode(), f"phone:{digits}".encode(), hashlib.sha256).hexdigest()


def _waiting_reports(db: Session, b: BusinessProfile) -> dict[BusinessReportReason, int]:
    """Reports no admin has decided on: deleting the listing doesn't make them go away."""
    return dict(db.execute(
        select(BusinessReport.reason, func.count()).where(
            BusinessReport.business_id == b.id,
            BusinessReport.status == BusinessReportStatus.open)
        .group_by(BusinessReport.reason)).tuples().all())


def _has_open_flag(db: Session, b: BusinessProfile) -> bool:
    return db.scalar(select(ModerationFlag.id).where(
        ModerationFlag.business_id == b.id, ModerationFlag.status == FlagStatus.open,
    ).limit(1)) is not None


def record(db: Session, b: BusinessProfile, reason: TombstoneReason, *,
           now: datetime | None = None) -> None:
    """Call before the listing goes."""
    now = now or _now()
    deleted = reason == TombstoneReason.deleted
    reports = _waiting_reports(db, b) if deleted else {}
    if (deleted and not reports and not _has_open_flag(db, b) and not b.review_count
            and b.suspended_at is None and b.held_at is None and b.new_revoked_at is None
            and now - _aware(b.created_at) < MISTAKE):
        return
    old = db.scalar(select(Tombstone).where(Tombstone.business_id == b.id))
    if old is not None:
        if deleted and old.reason == TombstoneReason.suspended:
            return  # deleting a suspended listing doesn't clear it
        db.delete(old)
        db.flush()

    def rough(value: float | None) -> float | None:
        return round(value, 3) if value is not None else None

    db.add(Tombstone(
        business_id=b.id, reason=reason, name=b.name, phone_hash=hash_phone(b.phone),
        latitude=rough(b.latitude), longitude=rough(b.longitude), rating=b.rating or 0,
        review_count=b.review_count or 0, reports=sum(reports.values()),
        report_reason=max(reports, key=reports.get).value if reports else "",
        owner_id=b.owner_id, created_at=now, expires_at=now + KEPT_FOR))
    db.flush()


def forget(db: Session, business_id: int) -> None:
    """An admin reinstated it."""
    db.execute(delete(Tombstone).where(Tombstone.business_id == business_id))


_FILLER = {"and", "the", "n"}


def _name_key(name: str) -> str:
    return "".join(w for w in re.split(r"[\W_]+", words(name).lower()) if w not in _FILLER)


def similar(a: str, b: str) -> bool:
    """The same name, near enough: "Brew & Bl00m", "Brew and Bloom Cafe"."""
    a, b = sorted((_name_key(a), _name_key(b)), key=len)
    if len(a) < 3:
        return False
    return (a == b or (len(a) >= 6 and a in b)
            or SequenceMatcher(None, a, b).ratio() >= SIMILAR)


@dataclass(frozen=True)
class Match:
    stone: Tombstone
    # "again": it looks like the removed listing, and is newer. "owner": it's newer and its
    # owner had that one suspended. "twin": it looks like one of its owner's that was
    # suspended, and was there before that.
    how: Literal["again", "owner", "twin"]


def match(db: Session, b: BusinessProfile, *, now: datetime | None = None) -> Match | None:
    """The removed listing this one looks like or belongs with, if any."""
    from app.services.business_service import distance_km  # avoids an import cycle

    now = now or _now()
    phone = hash_phone(b.phone)
    pinned = b.latitude is not None and b.longitude is not None
    ways = [and_(Tombstone.owner_id == b.owner_id,
                 Tombstone.reason == TombstoneReason.suspended)]
    if phone:
        ways.append(Tombstone.phone_hash == phone)
    if pinned:
        ways.append(and_(
            Tombstone.latitude.between(b.latitude - _NEAR_DEGREES, b.latitude + _NEAR_DEGREES),
            Tombstone.longitude.between(b.longitude - _NEAR_DEGREES,
                                        b.longitude + _NEAR_DEGREES)))
    else:  # leaving the pin off doesn't hide it
        ways.append(Tombstone.reason == TombstoneReason.suspended)

    def how(t: Tombstone) -> str | None:
        own = t.owner_id == b.owner_id and t.reason == TombstoneReason.suspended
        same_phone = bool(phone) and t.phone_hash == phone
        # Only listings added afterwards: an owner's other branches were already there, and
        # a suspended listing's own record is newer than it is.
        if _aware(t.created_at) > _aware(b.created_at):
            twin = own and t.business_id != b.id and (same_phone or similar(b.name, t.name))
            return "twin" if twin else None
        if not pinned and len(_name_key(b.name)) >= 6 and _name_key(b.name) == _name_key(t.name):
            return "again"
        if same_phone or (pinned and t.latitude is not None and distance_km(
                b.latitude, b.longitude, t.latitude, t.longitude) <= NEAR_KM
                and similar(b.name, t.name)):
            return "again"
        return "owner" if own else None

    found = [Match(t, h) for t in db.scalars(select(Tombstone).where(
        Tombstone.expires_at > now, or_(*ways))) if (h := how(t))]
    return max(found, default=None, key=lambda m: (
        m.stone.reason == TombstoneReason.suspended and m.how != "twin", m.how == "again",
        m.stone.reports, m.stone.review_count, m.stone.id))


def purge_old(db: Session, now: datetime | None = None) -> int:
    count = db.execute(delete(Tombstone).where(
        Tombstone.expires_at <= (now or _now()))).rowcount
    db.commit()
    return count
