"""Module 8 — holds and hides (SRS BR-26): the few cases where the system acts before a
person looks, because leaving the content up could get someone hurt or cheated.

* Hidden at once: a review or an owner's reply with faith hate, a blasphemy accusation, or
  someone's personal details (`HIDE_RULES`). Decided by the user on 10 Dec 2026.
* Held off Khojlo: a listing with any of those, named like a well-known brand, or like one
  that was suspended (`HOLD_RULES`).

Each function looks at the content's open flags and puts it in the state they call for, so
it's safe to call after anything changes: when the author fixes the text or an admin
dismisses the flag, the content comes back on its own. The person is always told.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import BusinessProfile, Offer
from app.models.campaign import Campaign
from app.models.moderation import ActionKind, FlagStatus, FlagTarget, ModerationFlag
from app.models.notification import NotificationKind
from app.models.review import Review
from app.services import notification_service as ns
from app.services import review_service as rs
from app.services import trust_service as ts
from app.services.moderation_rules import HIDE_RULES, HOLD_RULES
from app.services.moderation_service import Job, log_action, notice, now_utc


def _open_flags(db: Session, target: FlagTarget, target_id: int, rules: tuple[str, ...]
                ) -> list[ModerationFlag]:
    return list(db.scalars(select(ModerationFlag).where(
        ModerationFlag.target_type == target, ModerationFlag.target_id == target_id,
        ModerationFlag.status == FlagStatus.open, ModerationFlag.rule.in_(rules),
    ).order_by(ModerationFlag.id)))


def _jobs(*jobs: Job | None) -> list[Job]:
    return [j for j in jobs if j is not None]


def sync_review(db: Session, review: Review, *, now: datetime | None = None) -> list[Job]:
    now = now or now_utc()
    flags = _open_flags(db, FlagTarget.review, review.id, HIDE_RULES)
    b = review.business
    if flags and review.is_approved:
        review.is_approved, review.held_at = False, now
        rs.refresh_rating(db, b, now=now)
        log_action(db, admin=None, action=ActionKind.hide_review, target_type="review",
                   target_id=review.id, subject_user_id=review.user_id,
                   note=flags[0].detail, now=now)
        return _jobs(notice(
            db, review.author, NotificationKind.account, "Your review is being checked",
            f"Your review of {b.name} is hidden while Khojlo’s team looks at it. It may "
            "share someone’s details or attack someone’s faith. You can edit it.", now=now))
    if not flags and review.held_at is not None:
        review.is_approved, review.held_at = True, None
        rs.refresh_rating(db, b, now=now)
        log_action(db, admin=None, action=ActionKind.restore_review, target_type="review",
                   target_id=review.id, subject_user_id=review.user_id, now=now)
        return _jobs(notice(
            db, review.author, NotificationKind.account, "Your review is back",
            f"Your review of {b.name} is visible again.", ns.reviews_route(b), now=now))
    return []


def sync_reply(db: Session, review: Review, *, now: datetime | None = None) -> list[Job]:
    now = now or now_utc()
    flags = _open_flags(db, FlagTarget.reply, review.id, HIDE_RULES)
    b = review.business
    if flags and review.owner_reply and review.reply_held_at is None:
        review.reply_held_at = now
        log_action(db, admin=None, action=ActionKind.hide_reply, target_type="reply",
                   target_id=review.id, subject_user_id=b.owner_id, note=flags[0].detail,
                   now=now)
        return _jobs(notice(
            db, b.owner, NotificationKind.account, "Your reply is being checked",
            f"Your reply to a review of {b.name} is hidden while Khojlo’s team looks at it. "
            "It may share someone’s details or attack someone’s faith. You can edit it.",
            now=now))
    if not flags and review.reply_held_at is not None:
        review.reply_held_at = None
        if not review.owner_reply:
            return []
        log_action(db, admin=None, action=ActionKind.restore_reply, target_type="reply",
                   target_id=review.id, subject_user_id=b.owner_id, now=now)
        return _jobs(notice(
            db, b.owner, NotificationKind.account, "Your reply is back",
            f"Your reply to a review of {b.name} is visible again.", now=now))
    return []


def sync_business(db: Session, b: BusinessProfile, *, now: datetime | None = None
                  ) -> list[Job]:
    """Hold a listing, or put it back once nothing holds it."""
    now = now or now_utc()
    if b.suspended_at is not None:
        b.held_at, b.held_reason = None, ""
        return []
    flags = _open_flags(db, FlagTarget.business, b.id, HOLD_RULES)
    if flags and b.held_at is None and b.is_published:
        b.held_at, b.is_published = now, False
        rules = {f.rule for f in flags}
        b.held_reason = (
            "The name looks like a well-known brand. If you run one of its branches, Khojlo’s "
            "team will confirm it and put your listing up." if "brand_lookalike" in rules else
            "It looks like a listing that was taken off Khojlo, or you have one that was, so "
            "Khojlo’s team will look at it first." if "removed_before" in rules else
            "Something in the listing may share personal details or attack someone’s faith.")
        log_action(db, admin=None, action=ActionKind.hold_business, target_type="business",
                   target_id=b.id, subject_user_id=b.owner_id, note=flags[0].detail, now=now)
        return _jobs(notice(
            db, b.owner, NotificationKind.account, f"We’re checking {b.name} first",
            f"{b.held_reason} It isn’t on Khojlo yet, and you can edit it meanwhile.",
            "/business", now=now))
    if flags and b.held_at is not None:
        b.is_published = False
        return []
    if not flags and b.held_at is not None:
        b.held_at, b.held_reason, b.is_published = None, "", True
        log_action(db, admin=None, action=ActionKind.release_business,
                   target_type="business", target_id=b.id, subject_user_id=b.owner_id, now=now)
        return _jobs(
            notice(db, b.owner, NotificationKind.account, f"{b.name} is on Khojlo",
                   "The check is done. Customers can find your listing now.",
                   ns.business_route(b), now=now),
            ts.announce(db, b, now=now))
    return []


def sync_promotion(db: Session, promotion: Offer | Campaign, *, now: datetime | None = None
                   ) -> list[Job]:
    """Switch off an offer or campaign that breaks the same rules. The owner can switch it
    on again once it's fixed, or an admin has dismissed the flag."""
    now = now or now_utc()
    is_offer = isinstance(promotion, Offer)
    flags = _open_flags(db, FlagTarget.offer if is_offer else FlagTarget.campaign,
                        promotion.id, HIDE_RULES)
    if not flags or not (promotion.is_active if is_offer else promotion.is_published):
        return []
    if is_offer:
        promotion.is_active = False
    else:
        promotion.is_published = False
    b, name = promotion.business, promotion.title if is_offer else promotion.name
    log_action(
        db, admin=None, note=flags[0].detail, subject_user_id=b.owner_id,
        action=ActionKind.deactivate_offer if is_offer else ActionKind.unpublish_campaign,
        target_type="offer" if is_offer else "campaign", target_id=promotion.id, now=now)
    return _jobs(notice(
        db, b.owner, NotificationKind.account, f"“{name}” is being checked",
        f"We switched it off at {b.name}: it may share someone’s details or attack someone’s "
        "faith. Edit it, then switch it on again.", f"/offers/{b.id}", now=now))
