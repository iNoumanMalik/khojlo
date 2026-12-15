"""Storing, clearing and purging in-app activity (Module 10, SEC-11).

Implicit activity (taps, time on a page, Call / Directions / Share) is stored only while the
user's "Personalised feed" switch is on. "Not interested" choices are controls, not tracking:
they are kept even with the switch off, and "Clear activity history" leaves them.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models.activity import EventKind, UserEvent
from app.models.business import BusinessProfile, Category
from app.models.engagement import BusinessView
from app.models.user import User

RETENTION_DAYS = 90
MAX_DWELL_SECONDS = 600

# What the app may send. Impressions are written by the server when it answers /feed.
CLIENT_KINDS = {EventKind.tap, EventKind.dwell, EventKind.call, EventKind.directions,
                EventKind.share}
CHOICE_KINDS = {EventKind.hide, EventKind.less_category}


def _published_ids(db: Session, ids: Iterable[int]) -> set[int]:
    ids = set(ids)
    if not ids:
        return set()
    return set(db.scalars(select(BusinessProfile.id).where(
        BusinessProfile.id.in_(ids), BusinessProfile.is_published.is_(True))))


def record_client_events(db: Session, user: User, events: list[dict]) -> int:
    """Store a batch from the app; returns how many were kept. Events about a business that
    doesn't exist (or isn't listed) are dropped, not an error: the app can't know."""
    if not user.personalized_feed:
        return 0
    known = _published_ids(db, (e["business_id"] for e in events))
    kept = 0
    for e in events:
        if e["business_id"] not in known:
            continue
        value = None
        if e["kind"] == EventKind.dwell:
            value = max(0, min(int(e.get("value") or 0), MAX_DWELL_SECONDS))
        db.add(UserEvent(
            user_id=user.id, business_id=e["business_id"], kind=e["kind"],
            surface=e.get("surface") or "", position=e.get("position"), value=value,
            feed_id=e.get("feed_id"),
        ))
        kept += 1
    db.commit()
    return kept


def record_impressions(db: Session, user_id: int, feed_id: str,
                       shown: list[tuple[str, int, int]]) -> None:
    """What one feed load showed: (row key, position, business id)."""
    db.add_all(UserEvent(user_id=user_id, business_id=business_id, kind=EventKind.impression,
                         surface=surface[:24], position=position, feed_id=feed_id)
               for surface, position, business_id in shown)
    db.commit()


def record_impressions_later(user_id: int, feed_id: str,
                             shown: list[tuple[str, int, int]]) -> None:
    """Background task: log the impressions after the feed has been sent."""
    from app.core.database import session_scope

    with session_scope() as db:
        record_impressions(db, user_id, feed_id, shown)


def hidden_businesses(db: Session, user_id: int) -> set[int]:
    return set(db.scalars(select(UserEvent.business_id).where(
        UserEvent.user_id == user_id, UserEvent.kind == EventKind.hide)))


def hide_business(db: Session, user: User, business_id: int) -> bool:
    if not _published_ids(db, [business_id]):
        return False
    if not db.scalar(select(UserEvent.id).where(
            UserEvent.user_id == user.id, UserEvent.kind == EventKind.hide,
            UserEvent.business_id == business_id)):
        db.add(UserEvent(user_id=user.id, business_id=business_id, kind=EventKind.hide,
                         surface="feed"))
        db.commit()
    return True


def unhide_business(db: Session, user: User, business_id: int) -> None:
    db.execute(delete(UserEvent).where(
        UserEvent.user_id == user.id, UserEvent.kind == EventKind.hide,
        UserEvent.business_id == business_id))
    db.commit()


def show_fewer(db: Session, user: User, category_slug: str) -> bool:
    if not db.scalar(select(Category.id).where(Category.slug == category_slug)):
        return False
    db.add(UserEvent(user_id=user.id, category_slug=category_slug,
                     kind=EventKind.less_category, surface="feed"))
    db.commit()
    return True


def undo_show_fewer(db: Session, user: User, category_slug: str) -> None:
    """Undo the latest "show fewer" for the category (the app's Undo button)."""
    latest = db.scalar(select(UserEvent).where(
        UserEvent.user_id == user.id, UserEvent.kind == EventKind.less_category,
        UserEvent.category_slug == category_slug,
    ).order_by(UserEvent.created_at.desc(), UserEvent.id.desc()).limit(1))
    if latest is not None:
        db.delete(latest)
        db.commit()


def clear_activity(db: Session, user: User) -> None:
    """ "Clear activity history": forget taps, time on pages, calls, directions, shares and
    impressions, and detach the user's profile views (owners' view counts stay, as on
    account deletion). Saves, reviews, chats and "not interested" choices are the user's
    own content or settings and stay; search history has its own Clear button."""
    db.execute(delete(UserEvent).where(
        UserEvent.user_id == user.id, UserEvent.kind.not_in(CHOICE_KINDS)))
    db.execute(update(BusinessView).where(BusinessView.viewer_id == user.id)
               .values(viewer_id=None))
    db.commit()


def purge_old(db: Session, now: datetime | None = None) -> int:
    """Delete activity older than the retention period (SEC-11). Returns the row count."""
    now = now or datetime.now(timezone.utc)
    result = db.execute(delete(UserEvent).where(
        UserEvent.created_at < now - timedelta(days=RETENTION_DAYS)))
    db.commit()
    return result.rowcount or 0
