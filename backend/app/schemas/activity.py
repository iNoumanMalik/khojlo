from pydantic import BaseModel, Field

from app.models.activity import EventKind


class ActivityEventIn(BaseModel):
    kind: EventKind
    business_id: int
    # A feed row key ("for_you"), or "search", "map", "detail"...
    surface: str = Field(default="", max_length=24, pattern=r"^[a-z0-9_]*$")
    position: int | None = Field(default=None, ge=0, le=1000)
    # Seconds on the page, for "dwell".
    value: int | None = Field(default=None, ge=0)
    feed_id: str | None = Field(default=None, max_length=16, pattern=r"^[a-f0-9]*$")


class ActivityBatch(BaseModel):
    events: list[ActivityEventIn] = Field(max_length=50)


class ActivityBatchResult(BaseModel):
    stored: int


class HideRequest(BaseModel):
    business_id: int


class ShowFewerRequest(BaseModel):
    category_slug: str = Field(min_length=1, max_length=64)
