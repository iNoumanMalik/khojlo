"""Module 8 R2: "I'm here" check-ins (SRS FR-35, UC-20, SEC-12)."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.business import BusinessProfile
from app.models.check_in import CheckIn
from app.models.user import User
from app.schemas.check_in import CheckInAnswers, CheckInIn, CheckInOut
from app.services import check_in_service as visits
from app.services import verification_service as vs

router = APIRouter(tags=["check-ins"])


def check_in_out(row: CheckIn) -> CheckInOut:
    return CheckInOut(id=row.id, business_id=row.business_id, created_at=row.created_at,
                      answered=row.answered_at is not None)


@router.post("/businesses/{business_id}/check-in", response_model=CheckInOut,
             status_code=status.HTTP_201_CREATED, summary="I'm here")
def check_in(
    business_id: int,
    payload: CheckInIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CheckInOut:
    """Say you're at the shop. Your position is checked against its pin and not stored."""
    b = db.get(BusinessProfile, business_id)
    if b is None or not b.is_published:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business not found")
    try:
        row = visits.check_in(
            db, user, b, latitude=payload.latitude, longitude=payload.longitude,
            accuracy_m=payload.accuracy, is_mocked=payload.is_mocked)
    except visits.CheckInRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from None
    return check_in_out(row)


@router.put("/check-ins/{check_in_id}/answers", response_model=CheckInOut,
            summary="Was everything on the page right?")
def answer(
    check_in_id: int,
    payload: CheckInAnswers,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CheckInOut:
    row = db.get(CheckIn, check_in_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found")
    b = db.get(BusinessProfile, row.business_id)
    try:
        visits.answer(db, row, b, set(payload.wrong))
    except visits.CheckInRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from None
    jobs = vs.refresh(db, b)  # an open flag refers a ready business to an admin
    db.commit()
    db.refresh(row)
    for job in jobs:
        if job is not None:
            background_tasks.add_task(job)
    return check_in_out(row)
