"""Time of day (Module 10, M4): cafés in the morning, restaurants at dinner.

A fixed table, not learned: how well each kind of place fits each part of the day, 0..1, in
the businesses' local time (`BUSINESS_TIMEZONE`). Kinds of place not in a part's table get 0,
so this only ever lifts places that suit the hour; it never pushes others down.
"""
from __future__ import annotations

from datetime import datetime

from app.services.hours import to_local

# (first hour, label for the card) — each part runs until the next one starts.
PARTS = [
    (6, "morning", "Good for the morning"),
    (11, "lunch", "Good for lunch"),
    (15, "afternoon", "Good for this afternoon"),
    (18, "evening", "Good for this evening"),
    (23, "late", "Good for late night"),
]

FIT: dict[str, dict[str, float]] = {
    "morning": {"cafes": 1.0, "bakeries": 1.0, "gym": 1.0, "street-food": 0.6,
                "grocery": 0.6, "pharmacy": 0.4, "healthcare": 0.4},
    "lunch": {"restaurants": 1.0, "fast-food": 1.0, "street-food": 1.0, "cafes": 0.5},
    "afternoon": {"cafes": 1.0, "bakeries": 1.0, "clothing": 0.7, "tailors": 0.7,
                  "beauty": 0.7, "barbers": 0.7, "books": 0.7, "shopping": 0.7},
    "evening": {"restaurants": 1.0, "fast-food": 1.0, "street-food": 1.0, "gaming": 1.0,
                "gym": 0.7, "bakeries": 0.6, "cafes": 0.5, "clothing": 0.5},
    "late": {"street-food": 0.8, "fast-food": 0.8, "pharmacy": 0.6, "healthcare": 0.5},
}


def part_of_day(now: datetime) -> tuple[str, str]:
    """(part key, card label) for the local hour."""
    hour = to_local(now).hour
    current = PARTS[-1]  # 23:00 to 06:00 wraps round midnight
    for start, key, label in PARTS:
        if hour >= start:
            current = (start, key, label)
    return current[1], current[2]


def fit(category_slug: str | None, now: datetime) -> float:
    if not category_slug:
        return 0.0
    return FIT[part_of_day(now)[0]].get(category_slug, 0.0)
