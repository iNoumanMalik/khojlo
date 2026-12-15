from datetime import datetime

from pydantic import BaseModel, Field

from app.core.config import settings
from app.schemas.business import BusinessCard


class KaiAsk(BaseModel):
    text: str = Field(min_length=1, max_length=settings.KAI_MAX_MESSAGE_CHARS)
    conversation_id: int | None = None
    # Set when asked from a business page ("Ask Kai about this place").
    business_id: int | None = None
    # Used on the server for distance only; never sent to the model.
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


class KaiMessageOut(BaseModel):
    id: int
    role: str
    text: str
    cards: list[BusinessCard] = []
    feedback: int | None = None
    is_fallback: bool = False
    created_at: datetime


class KaiConversationOut(BaseModel):
    id: int | None
    business_id: int | None = None
    messages: list[KaiMessageOut] = []


class KaiReply(BaseModel):
    conversation_id: int
    message: KaiMessageOut


class KaiStatus(BaseModel):
    available: bool
    max_message_chars: int
    per_hour: int
    per_day: int


class KaiFeedback(BaseModel):
    value: int | None = Field(description="1 (helpful), -1 (not helpful) or null to clear")
