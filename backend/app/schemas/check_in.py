"""Module 8 R2: check-ins (FR-35)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class CheckInIn(BaseModel):
    """Where the phone is now. Compared with the shop's pin and not kept (SEC-12)."""

    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    # Metres, as the phone reports it.
    accuracy: float = Field(ge=0, allow_inf_nan=False)
    # Android says when another app is making the location up.
    is_mocked: bool = False


class CheckInOut(BaseModel):
    id: int
    business_id: int
    created_at: datetime
    # Whether they've said if the page was right.
    answered: bool = False


class CheckInAnswers(BaseModel):
    """What was wrong on the page; empty when it was all right."""

    wrong: list[Literal["hours", "prices", "location", "closed"]] = Field(
        default_factory=list, max_length=4)
