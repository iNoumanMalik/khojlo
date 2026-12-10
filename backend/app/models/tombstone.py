"""Module 8 R2: a short record of a listing that was deleted or suspended (SEC-13), so that
adding it again doesn't wipe its history (`services/tombstone_service.py`). Kept for a year.

It outlives the listing and its owner's account, so it holds as little as it can: no owner,
the phone number only as a keyed hash, and the pin to about 100 m.
"""
import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class TombstoneReason(str, enum.Enum):
    deleted = "deleted"  # by its owner, or with their account
    suspended = "suspended"  # by an admin


class Tombstone(Base):
    __tablename__ = "tombstones"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Not a foreign key: the business may be gone.
    business_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    reason: Mapped[TombstoneReason] = mapped_column(
        Enum(TombstoneReason, name="tombstone_reason", native_enum=False, length=16))
    name: Mapped[str] = mapped_column(String(160))
    phone_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    rating: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"))
    review_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
