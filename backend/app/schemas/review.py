"""Module 5 — review request and response bodies."""
import enum
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.review import ReportReason
from app.schemas.media import PhotoOut

MAX_COMMENT = 1000
MAX_REPLY = 1000
MAX_PHOTOS = 3


class ReviewSort(str, enum.Enum):
    relevant = "relevant"  # verified reviewers first, then reviews with text/photos, helpful, new
    recent = "recent"
    highest = "highest"
    lowest = "lowest"
    helpful = "helpful"


class ReviewAuthor(BaseModel):
    id: int
    # "Hassan R.": first name and last initial, as in the SDD mockup.
    name: str
    initials: str
    tone: str
    avatar: PhotoOut | None = None
    # Verified email: shown with a badge and listed first (Module 5 decision 2a).
    is_verified: bool


class OwnerReply(BaseModel):
    text: str
    created_at: datetime
    # Hidden until an admin looks (BR-26); only its writer sees it meanwhile.
    under_review: bool = False


class ReviewOut(BaseModel):
    id: int
    business_id: int
    rating: int
    comment: str
    photos: list[PhotoOut] = []
    author: ReviewAuthor
    created_at: datetime
    # Set when the author edited it ("edited").
    updated_at: datetime | None = None
    # The writer checked in at the shop in the 30 days before (FR-35).
    visited: bool = False
    helpful_count: int = 0
    owner_reply: OwnerReply | None = None
    # About the viewer:
    is_mine: bool = False
    voted_helpful: bool = False
    reported: bool = False
    # False when a moderator hid it; only ever visible to its author.
    is_visible: bool = True
    # Hidden automatically until an admin looks (BR-26); only its author sees it.
    under_review: bool = False


class ReviewSummary(BaseModel):
    # The rating shown everywhere: weighted by how trusted the reviewers are (FR-36).
    average: float
    # The simple average of the stars, for the "How this rating works" sheet.
    plain_average: float = 0.0
    count: int
    # Reviews per star, keys "1"…"5".
    distribution: dict[int, int]
    with_photos: int = 0
    # How many came from people who checked in at the shop.
    visited: int = 0
    # Only for the business's owner: reviews still waiting for a reply.
    unreplied: int | None = None


class ReviewPage(BaseModel):
    summary: ReviewSummary
    items: list[ReviewOut]
    # Reviews matching the star/photo filters (the summary always covers all of them).
    total: int
    limit: int
    offset: int
    sort: ReviewSort
    # The viewer's own review of this business, shown first with Edit / Delete.
    mine: ReviewOut | None = None
    # Whether the viewer may write a review now (signed in, not the owner, none yet).
    can_review: bool = False
    # Why a signed-in customer can't write one yet (BR-28), in words for the app to show.
    review_wait: str | None = None
    # Verifying their email is what it's waiting for.
    verify_email: bool = False
    # The viewer owns the business, so they can reply.
    is_owner: bool = False


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5, description="1–5 stars")
    comment: str = Field(default="", max_length=MAX_COMMENT)
    # Keys from POST /media, in display order.
    photos: list[str] = Field(default_factory=list, max_length=MAX_PHOTOS)
    # "Nobody paid me or gave me a discount for this review" (BR-28). Must be ticked.
    pledge: bool = False


class ReviewUpdate(BaseModel):
    """Partial update: omitted fields stay as they are."""

    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, max_length=MAX_COMMENT)
    photos: list[str] | None = Field(default=None, max_length=MAX_PHOTOS)


class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_REPLY)


class ReportIn(BaseModel):
    reason: ReportReason
    note: str = Field(default="", max_length=500)


class HelpfulOut(BaseModel):
    helpful_count: int
    voted_helpful: bool


class ReviewedBusiness(BaseModel):
    id: int
    name: str
    tone: str
    cover: PhotoOut | None = None
    category_label: str | None = None


class MyReview(ReviewOut):
    business: ReviewedBusiness
