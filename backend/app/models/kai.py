"""Module 7: Kai, the AI assistant (SRS FR-13, UC-8).

A conversation belongs to one user. `business_id` is set when it was opened from a business
page ("Ask Kai about this place"). Assistant replies are stored with their `[[id]]` tags so
follow-ups like "tell me about the second one" work; the tags are turned into names and
cards when a message is read.
"""
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class KaiConversation(Base):
    __tablename__ = "kai_conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # Set when opened from a business page; None means general Kai.
    business_id: Mapped[int | None] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )

    messages = relationship(
        "KaiMessage", back_populates="conversation", cascade="all, delete-orphan",
        order_by="KaiMessage.id",
    )


class KaiMessage(Base):
    __tablename__ = "kai_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("kai_conversations.id", ondelete="CASCADE"), index=True
    )
    # Denormalised from the conversation so the per-user hourly/daily limits are one query.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(12))  # "user" or "assistant"
    content: Mapped[str] = mapped_column(Text)
    # Business ids the reply cites (cards are built from these when the message is read).
    cited_ids: Mapped[list] = mapped_column(JSON, default=list)
    provider: Mapped[str | None] = mapped_column(String(24), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # True when the server replaced the model's answer with the fixed fallback.
    is_fallback: Mapped[bool] = mapped_column(default=False)
    feedback: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)  # 1 or -1
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )

    conversation = relationship("KaiConversation", back_populates="messages")
