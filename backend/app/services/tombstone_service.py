"""Module 8 R2: remembering listings that were deleted or suspended (SEC-13), so deleting a
bad listing and adding it again doesn't start it off clean.

A new listing that looks like one of them, by its phone number or by a similar name close
by, isn't "New". If the old one was suspended it's also held for an admin (BR-26), through
the flags in `moderation_rules.check_business`.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.business import BusinessProfile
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


def record(db: Session, b: BusinessProfile, reason: TombstoneReason, *,
           now: datetime | None = None) -> None:
    """Call before the listing goes."""
    now = now or _now()
    deleted = reason == TombstoneReason.deleted
    if (deleted and not b.review_count and b.suspended_at is None and b.held_at is None
            and b.new_revoked_at is None and now - _aware(b.created_at) < MISTAKE):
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
        review_count=b.review_count or 0, created_at=now, expires_at=now + KEPT_FOR))
    db.flush()


def forget(db: Session, business_id: int) -> None:
    """An admin reinstated it."""
    db.execute(delete(Tombstone).where(Tombstone.business_id == business_id))


def _name_key(name: str) -> str:
    return re.sub(r"[\W_]+", "", words(name).lower())


def _similar(a: str, b: str) -> bool:
    a, b = _name_key(a), _name_key(b)
    if min(len(a), len(b)) < 3:
        return False
    return a == b or SequenceMatcher(None, a, b).ratio() >= SIMILAR


def match(db: Session, b: BusinessProfile, *, now: datetime | None = None) -> Tombstone | None:
    """The removed listing this newer one looks like, if any: a suspended one first."""
    from app.services.business_service import distance_km  # avoids an import cycle

    now = now or _now()
    phone = hash_phone(b.phone)
    ways = [Tombstone.phone_hash == phone] if phone else []
    if b.latitude is not None and b.longitude is not None:
        ways.append(and_(
            Tombstone.latitude.between(b.latitude - _NEAR_DEGREES, b.latitude + _NEAR_DEGREES),
            Tombstone.longitude.between(b.longitude - _NEAR_DEGREES,
                                        b.longitude + _NEAR_DEGREES)))
    if not ways:
        return None

    def same(t: Tombstone) -> bool:
        if phone and t.phone_hash == phone:
            return True
        return (t.latitude is not None and _similar(b.name, t.name) and distance_km(
            b.latitude, b.longitude, t.latitude, t.longitude) <= NEAR_KM)

    found = [t for t in db.scalars(select(Tombstone).where(
        Tombstone.expires_at > now, or_(*ways)))
        # Only listings added afterwards: an owner's other branches were already there, and
        # a suspended listing's own record is newer than it is.
        if _aware(t.created_at) <= _aware(b.created_at) and same(t)]
    return max(found, default=None, key=lambda t: (
        t.reason == TombstoneReason.suspended, t.review_count, t.id))


def purge_old(db: Session, now: datetime | None = None) -> int:
    count = db.execute(delete(Tombstone).where(
        Tombstone.expires_at <= (now or _now()))).rowcount
    db.commit()
    return count
