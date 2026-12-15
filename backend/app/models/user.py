import enum
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.database import Base
from app.core.inbox import inbox_key
from app.core.privacy import PRIVACY_POLICY_VERSION


class UserRole(str, enum.Enum):
    customer = "customer"
    business_owner = "business_owner"
    admin = "admin"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    # Set from `email`: which mailbox it reaches. One account each (BR-28), though accounts
    # from before this may share one.
    inbox: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    # null for accounts created via a social provider (e.g. Google) that never set a password.
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    google_id: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=32), default=UserRole.customer, nullable=False
    )
    avatar_tone: Mapped[str] = mapped_column(String(16), default="gold")
    phone: Mapped[str | None] = mapped_column(String(24), nullable=True)
    # Profile photo; initials on `avatar_tone` are shown when there's none. `use_alter`
    # because media also points back at users (the uploader).
    avatar_media_id: Mapped[int | None] = mapped_column(
        ForeignKey("media.id", ondelete="SET NULL", use_alter=True, name="fk_users_avatar_media"),
        nullable=True,
    )
    # list of interest slugs powering personalization ("food", "gym", ...)
    interests: Mapped[list] = mapped_column(JSON, default=list)
    # Notification types the user turned off, e.g. {"offers": false}. Missing keys mean on.
    notification_prefs: Mapped[dict] = mapped_column(
        JSON, default=dict, server_default=text("'{}'")
    )
    # Module 10: "Personalised feed" switch. Off: the feed isn't ranked from the user's
    # activity and taps aren't logged (hidden places stay hidden).
    personalized_feed: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # The privacy policy version the user last agreed to, and when (null: never agreed,
    # e.g. a Google sign-up or an account from before consent was recorded).
    privacy_policy_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    privacy_consent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    # ── Module 8: account moderation. A banned or suspended account can't sign in or
    # use the API; `suspension_reason` is a `ModerationReason` value. ──
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    suspended_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    suspension_reason: Mapped[str | None] = mapped_column(String(16), nullable=True)

    businesses = relationship(
        "BusinessProfile", back_populates="owner", cascade="all, delete-orphan",
        foreign_keys="BusinessProfile.owner_id",
    )
    saved_lists = relationship(
        "SavedList", back_populates="user", cascade="all, delete-orphan"
    )
    avatar = relationship("Media", foreign_keys=[avatar_media_id], lazy="joined")

    @validates("email")
    def _set_inbox(self, _key: str, email: str) -> str:
        self.inbox = inbox_key(email)
        return email

    @property
    def has_password(self) -> bool:
        return self.hashed_password is not None

    @property
    def needs_privacy_consent(self) -> bool:
        """True until the user agrees to the current privacy policy."""
        return self.privacy_policy_version != PRIVACY_POLICY_VERSION

    def record_privacy_consent(self) -> None:
        self.privacy_policy_version = PRIVACY_POLICY_VERSION
        self.privacy_consent_at = _utcnow()

    @property
    def initials(self) -> str:
        parts = [p for p in self.full_name.split() if p]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][0].upper()
        return (parts[0][0] + parts[-1][0]).upper()
