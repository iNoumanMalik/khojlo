"""Kai, the AI assistant (SRS FR-13, UC-8). Read-only: it can search and explain, nothing else."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_now
from app.core.config import settings
from app.core.database import get_db
from app.models.business import BusinessProfile
from app.models.kai import KaiConversation, KaiMessage
from app.models.user import User
from app.schemas.kai import (
    KaiAsk,
    KaiConversationOut,
    KaiFeedback,
    KaiMessageOut,
    KaiReply,
    KaiStatus,
)
from app.services.kai import service
from app.services.llm import build_chain

router = APIRouter(prefix="/kai", tags=["kai"])


def get_kai_model():
    """The provider chain. Tests override this with `FakeKai`."""
    chain = build_chain()
    if not settings.KAI_ENABLED or not chain:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Kai isn't set up yet.")
    return chain


def _fail(exc: service.KaiError) -> HTTPException:
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
    return HTTPException(exc.status_code, exc.detail, headers=headers)


def _out(db: Session, m: KaiMessage, *, origin=None, now=None) -> KaiMessageOut:
    text, cards = service.render(db, m.content, m.cited_ids or [], origin=origin, now=now)
    return KaiMessageOut(id=m.id, role=m.role, text=text, cards=cards, feedback=m.feedback,
                         is_fallback=m.is_fallback, created_at=m.created_at)


@router.get("/status", response_model=KaiStatus)
def kai_status(_: User = Depends(get_current_user)) -> KaiStatus:
    return KaiStatus(
        available=settings.KAI_ENABLED and bool(build_chain()),
        max_message_chars=settings.KAI_MAX_MESSAGE_CHARS,
        per_hour=settings.KAI_USER_LIMIT_PER_HOUR,
        per_day=settings.KAI_USER_LIMIT_PER_DAY,
    )


@router.get("/conversations/latest", response_model=KaiConversationOut)
def latest(
    business_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
) -> KaiConversationOut:
    """The user's latest chat (general, or about one business). Empty when there is none."""
    conv = service.latest_conversation(db, user, business_id=business_id, now=now)
    if conv is None:
        return KaiConversationOut(id=None, business_id=business_id)
    return KaiConversationOut(id=conv.id, business_id=conv.business_id,
                              messages=[_out(db, m, now=now) for m in conv.messages])


@router.post("/messages", response_model=KaiReply, summary="Ask Kai")
def ask(
    body: KaiAsk,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    model=Depends(get_kai_model),
    now: datetime = Depends(get_now),
) -> KaiReply:
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "Write a question for Kai.")
    if (body.lat is None) != (body.lng is None):
        raise HTTPException(422, "Provide both lat and lng, or neither.")
    if body.business_id is not None:
        b = db.get(BusinessProfile, body.business_id)
        if b is None or not b.is_published or b.suspended_at is not None:
            raise HTTPException(404, "Business not found")
    origin = (body.lat, body.lng) if body.lat is not None else None

    try:
        service.acquire(user.id)
    except service.KaiError as exc:
        raise _fail(exc)
    try:
        service.check_limits(db, user.id, now)
        conv = service.find_or_create_conversation(
            db, user, conversation_id=body.conversation_id, business_id=body.business_id,
            now=now)
        history_conv = conv
        # The question counts toward the limits even if the model then fails.
        db.add(KaiMessage(conversation_id=conv.id, user_id=user.id, role="user",
                          content=text, created_at=now))
        db.commit()
        db.refresh(history_conv)
        turn, ms = service.timed(lambda: service.run_turn(
            db, model, _without_last(history_conv), text, now=now, origin=origin))
    except service.KaiError as exc:
        raise _fail(exc)
    finally:
        service.release(user.id)

    reply = KaiMessage(
        conversation_id=conv.id, user_id=user.id, role="assistant", content=turn.text,
        cited_ids=turn.cited_ids, provider=turn.provider, input_tokens=turn.input_tokens,
        output_tokens=turn.output_tokens, latency_ms=ms, is_fallback=turn.is_fallback,
        created_at=now)
    db.add(reply)
    conv.updated_at = now
    db.commit()
    db.refresh(reply)
    return KaiReply(conversation_id=conv.id, message=_out(db, reply, origin=origin, now=now))


class _without_last:
    """The conversation as the model should see its history: the question just stored is
    passed separately, so it isn't repeated."""

    def __init__(self, conv: KaiConversation):
        self.id = conv.id
        self.business_id = conv.business_id
        self.messages = conv.messages[:-1]


@router.put("/messages/{message_id}/feedback", status_code=status.HTTP_204_NO_CONTENT)
def feedback(
    message_id: int,
    body: KaiFeedback,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    m = db.get(KaiMessage, message_id)
    if m is None or m.user_id != user.id or m.role != "assistant":
        raise HTTPException(404, "Message not found")
    if body.value not in (1, -1, None):
        raise HTTPException(422, "Feedback must be 1, -1 or null.")
    m.feedback = body.value
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def clear(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    """The Clear button: deletes the conversation and its messages."""
    conv = db.get(KaiConversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    db.delete(conv)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
