"""Module 8 R2: "I'm here", proof that someone visited a business (SRS FR-35, SEC-12).

A check-in says who, which business and when. The visitor's coordinates are only compared
with the shop's pin and then thrown away, so there is no column for them here. Kept 90 days
(`app.jobs.activity_purge`) and deleted with the account.
"""
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CheckIn(Base):
    __tablename__ = "check_ins"
    __table_args__ = (
        # Once a day at each business.
        UniqueConstraint("user_id", "business_id", "day", name="uq_check_in_day"),
        Index("ix_check_ins_business_created", "business_id", "created_at"),
        Index("ix_check_ins_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    # The local day, for the limit above.
    day: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    # "Was everything on the page right?", once answered. None: not answered, or the owner
    # has changed that detail since, so the answer no longer says anything.
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hours_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    prices_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    location_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # "It has closed for good."
    closed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
