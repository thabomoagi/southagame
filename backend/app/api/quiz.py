from __future__ import annotations

import base64
from datetime import datetime
import hashlib
import hmac
from typing import Literal
import uuid

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.services.quiz_service import (
    SubmittedAnswer,
    complete_quiz_round,
    start_quiz_round,
)
from app.core.auth import get_optional_auth_user_id

router = APIRouter(prefix="/rounds", tags=["rounds"])

GUEST_COOKIE_NAME = "southagame_guest"


class StartRoundResponse(BaseModel):
    round_token: str
    started_at: datetime
    expires_at: datetime
    time_limit_seconds: int
    questions: list[dict]


class AnswerInput(BaseModel):
    question_id: int
    selected_option_index: int | None = Field(default=None, ge=0, le=3)


class CompleteRoundRequest(BaseModel):
    round_token: str
    answers: list[AnswerInput]


class CompleteRoundResponse(BaseModel):
    score: int
    total: int
    elapsed_seconds: float
    quota_counted: bool


def _sign_guest_id(guest_id: str) -> str:
    sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        guest_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    raw = f"{guest_id}.{sig}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _verify_guest_cookie(cookie_val: str | None) -> str | None:
    if not cookie_val:
        return None
    try:
        padded = cookie_val + "=" * (-len(cookie_val) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        guest_id, sig = decoded.split(".", 1)
        expected = hmac.new(
            settings.secret_key.encode("utf-8"),
            guest_id.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if hmac.compare_digest(sig, expected) and guest_id:
            return guest_id
    except Exception:
        return None
    return None


def _resolve_actor(
    auth_user_id: str | None,
    guest_cookie: str | None,
) -> tuple[Literal["guest", "user"], str, str | None]:
    if auth_user_id and auth_user_id.strip():
        return "user", auth_user_id.strip(), None

    verified_guest_id = _verify_guest_cookie(guest_cookie)
    if verified_guest_id:
        return "guest", verified_guest_id, None

    new_guest_id = str(uuid.uuid4())
    return "guest", new_guest_id, _sign_guest_id(new_guest_id)


def _set_guest_cookie(response: Response, signed_value: str) -> None:
    response.set_cookie(
        key=GUEST_COOKIE_NAME,
        value=signed_value,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 30,
    )


@router.post("/start", response_model=StartRoundResponse)
async def start_round(
    response: Response,
    db: AsyncSession = Depends(get_db),
    auth_user_id: str | None = Depends(get_optional_auth_user_id),
    southagame_guest: str | None = Cookie(default=None),
) -> StartRoundResponse:
    actor_type, actor_id, new_signed_cookie = _resolve_actor(auth_user_id, southagame_guest)
    started = await start_quiz_round(db, actor_type=actor_type, actor_id=actor_id)

    if new_signed_cookie:
        _set_guest_cookie(response, new_signed_cookie)

    return StartRoundResponse(
        round_token=started.round_token,
        started_at=started.started_at,
        expires_at=started.expires_at,
        time_limit_seconds=started.time_limit_seconds,
        questions=[
            {"id": q.id, "prompt": q.prompt, "options": q.options}
            for q in started.questions
        ],
    )


@router.post("/complete", response_model=CompleteRoundResponse)
async def complete_round(
    body: CompleteRoundRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    auth_user_id: str | None = Depends(get_optional_auth_user_id),
    southagame_guest: str | None = Cookie(default=None),
) -> CompleteRoundResponse:
    actor_type, actor_id, new_signed_cookie = _resolve_actor(auth_user_id, southagame_guest)
    if new_signed_cookie:
        _set_guest_cookie(response, new_signed_cookie)

    result = await complete_quiz_round(
        db,
        actor_type=actor_type,
        actor_id=actor_id,
        round_token=body.round_token,
        answers=[
            SubmittedAnswer(
                question_id=a.question_id,
                selected_option_index=a.selected_option_index,
            )
            for a in body.answers
        ],
    )

    if result.quota_counted and actor_type == "guest":
        # Re-issue signed cookie so guest session stays anchored after round completion
        _set_guest_cookie(response, _sign_guest_id(actor_id))

    return CompleteRoundResponse(
        score=result.score,
        total=result.total,
        elapsed_seconds=result.elapsed_seconds,
        quota_counted=result.quota_counted,
    )