from pydantic import BaseModel

from app.schemas.business import BusinessCard, CategoryOut
from app.schemas.campaign import CampaignBanner


class FeedSection(BaseModel):
    # featured | for_you | because_you_saved | new_near_you | trending | nearby | more_for_you
    key: str
    title: str
    subtitle: str = ""
    layout: str  # hero | horizontal | list | stack
    businesses: list[BusinessCard]


class FeedResponse(BaseModel):
    greeting: str
    headline: str
    categories: list[CategoryOut]
    sections: list[FeedSection]
    # Live promotional campaigns, shown as banners at the top of Home.
    campaigns: list[CampaignBanner] = []
    # Module 10: identifies this feed load, so taps can be matched to the row they came
    # from; `personalized` is false when signed out or with the switch off.
    feed_id: str = ""
    personalized: bool = False
    # Where the endless "More for you" list continues (GET /feed/more?page=1...).
    has_more: bool = False


class WhyFactor(BaseModel):
    key: str  # match | similar | fresh | near | quality | trending | small | now | time | fatigue | fewer
    label: str
    detail: str
    points: float  # out of 100; negative for fatigue and "show fewer"


class WhyResponse(BaseModel):
    """Module 10, "Why am I seeing this?": every part of one business's score for this user."""
    business_id: int
    reason: str
    personalized: bool
    score: float  # out of 100, the sum of the factors
    factors: list[WhyFactor]
