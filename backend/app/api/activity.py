"""Module 10: the app's activity log and the "not interested" controls (SRS FR-22, FR-34).

    POST   /activity/events            a batch of taps, time on a page, Call / Directions / Share
    POST   /activity/hide              "Not interested in this place"   (DELETE …/hide/{id}: Undo)
    POST   /activity/show-fewer        "Show fewer <category>"          (DELETE …/show-fewer/{slug})
    DELETE /activity                   "Clear activity history"
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.rate_limit import FailureLimiter
from app.models.user import User
from app.schemas.activity import (
    ActivityBatch,
    ActivityBatchResult,
    HideRequest,
    ShowFewerRequest,
)
from app.services.recs import events as activity
from app.services.recs.events import CLIENT_KINDS

router = APIRouter(prefix="/activity", tags=["activity"])

# A normal session sends a few events a minute; this stops a buggy or hostile client
# from filling the table. In memory, like the other limiters (one API process).
EVENTS_PER_WINDOW = 600
event_limiter = FailureLimiter(limit=EVENTS_PER_WINDOW, window=10 * 60)


@router.post("/events", response_model=ActivityBatchResult)
def post_events(
    payload: ActivityBatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActivityBatchResult:
    wrong = [e.kind.value for e in payload.events if e.kind not in CLIENT_KINDS]
    if wrong:
        raise HTTPException(status_code=422, detail=f"Unsupported event kind: {wrong[0]}")
    retry = event_limiter.retry_after(user.id)
    if retry:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="Too many events", headers={"Retry-After": str(retry)})
    for _ in payload.events:
        event_limiter.record(user.id)
    stored = activity.record_client_events(db, user, [e.model_dump() for e in payload.events])
    return ActivityBatchResult(stored=stored)


@router.post("/hide", status_code=status.HTTP_204_NO_CONTENT)
def hide(payload: HideRequest, user: User = Depends(get_current_user),
         db: Session = Depends(get_db)) -> None:
    if not activity.hide_business(db, user, payload.business_id):
        raise HTTPException(status_code=404, detail="Business not found")


@router.delete("/hide/{business_id}", status_code=status.HTTP_204_NO_CONTENT)
def unhide(business_id: int, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)) -> None:
    activity.unhide_business(db, user, business_id)


@router.post("/show-fewer", status_code=status.HTTP_204_NO_CONTENT)
def show_fewer(payload: ShowFewerRequest, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)) -> None:
    if not activity.show_fewer(db, user, payload.category_slug):
        raise HTTPException(status_code=404, detail="Category not found")


@router.delete("/show-fewer/{category_slug}", status_code=status.HTTP_204_NO_CONTENT)
def undo_show_fewer(category_slug: str, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> None:
    activity.undo_show_fewer(db, user, category_slug)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    activity.clear_activity(db, user)
