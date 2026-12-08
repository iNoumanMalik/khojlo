"""In-app activity that personalizes the Home feed (Module 10, SRS FR-22, SEC-11).

Saves, reviews, chats, profile views and searches already have their own tables; this one
holds only what nothing else records: card taps, time on a business page, Call / Directions
/ Share taps, what the feed showed, and "not interested". Signed-in users only, kept 90 days
(`app.jobs.activity_purge`), deleted with the account.
"""
import enum
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EventKind(str, enum.Enum):
    impression = "impression"  # the feed showed the card (written by the server)
    tap = "tap"  # opened the business from a card
    dwell = "dwell"  # seconds spent on the business page (`value`)
    call = "call"
    directions = "directions"
    share = "share"
    hide = "hide"  # "Not interested in this place"
    less_category = "less_category"  # "Show fewer <category>"


class UserEvent(Base):
    __tablename__ = "user_events"
    __table_args__ = (
        Index("ix_user_events_user_created", "user_id", "created_at"),
        Index("ix_user_events_business_kind", "business_id", "kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    business_id: Mapped[int | None] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True
    )
    # Set for `less_category`.
    category_slug: Mapped[str | None] = mapped_column(String(64), nullable=True)
    kind: Mapped[EventKind] = mapped_column(
        Enum(EventKind, name="user_event_kind", native_enum=False, length=16)
    )
    # Where it happened: a feed row ("for_you", "new_near_you"), "search", "map", "detail"...
    surface: Mapped[str] = mapped_column(String(24), default="", server_default=text("''"))
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Seconds, for `dwell`.
    value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Which feed load showed or led to it, to measure taps per row and position.
    feed_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )
