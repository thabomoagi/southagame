from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import GuestSession, Question, UserProfile

ROUND_QUESTION_COUNT = 5
ROUND_TIME_LIMIT_SECONDS = 30
NETWORK_GRACE_SECONDS = 3
PLAYER_DAILY_ROUND_LIMIT = 20
ROLLING_WINDOW = timedelta(hours=24)


@dataclass(slots=True)
class QuestionPayload:
    id: int
    prompt: str
    options: list[str]


@dataclass(slots=True)
class StartedRound:
    round_token: str
    started_at: datetime
    expires_at: datetime
    time_limit_seconds: int
    questions: list[QuestionPayload]


@dataclass(slots=True)
class SubmittedAnswer:
    question_id: int
    selected_option_index: int | None


@dataclass(slots=True)
class RoundResult:
    score: int
    total: int
    elapsed_seconds: float
    quota_counted: bool


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _signing_key() -> bytes:
    secret = getattr(settings, "secret_key", None) or getattr(settings, "database_url", "southagame-dev-secret")
    return secret.encode("utf-8")


def _sign_round_payload(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    encoded = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = hmac.new(_signing_key(), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{encoded}.{sig}"


def _verify_round_payload(token: str) -> dict:
    try:
        encoded, sig = token.split(".", 1)
        expected_sig = hmac.new(_signing_key(), encoded.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid signature")
        padded = encoded + "=" * (-len(encoded) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Invalid payload")
        return data
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or tampered round token.",
        ) from exc


async def get_or_create_guest_session(db: AsyncSession, guest_id: str) -> GuestSession:
    result = await db.execute(select(GuestSession).where(GuestSession.guest_id == guest_id))
    guest = result.scalar_one_or_none()
    if guest is None:
        guest = GuestSession(guest_id=guest_id, completed_round=False)
        db.add(guest)
        await db.flush()
    return guest


async def get_or_create_user_profile(db: AsyncSession, auth_user_id: str) -> UserProfile:
    result = await db.execute(select(UserProfile).where(UserProfile.auth_user_id == auth_user_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        profile = UserProfile(
            auth_user_id=auth_user_id,
            role="player",
            daily_rounds_used=0,
            window_started_at=None,
        )
        db.add(profile)
        await db.flush()
    return profile


async def _enforce_start_quota(
    db: AsyncSession,
    *,
    actor_type: Literal["guest", "user"],
    actor_id: str,
    now: datetime,
) -> None:
    if actor_type == "guest":
        guest = await get_or_create_guest_session(db, actor_id)
        if guest.completed_round:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Guest round limit reached (1 round per guest session).",
            )
        return

    profile = await get_or_create_user_profile(db, actor_id)
    if profile.role == "admin":
        return

    if profile.window_started_at is not None:
        window_start = profile.window_started_at
        if window_start.tzinfo is None:
            window_start = window_start.replace(tzinfo=timezone.utc)
        if now - window_start < ROLLING_WINDOW and profile.daily_rounds_used >= PLAYER_DAILY_ROUND_LIMIT:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Daily limit of 20 completed rounds reached for your active 24-hour window.",
            )


async def start_quiz_round(
    db: AsyncSession,
    *,
    actor_type: Literal["guest", "user"],
    actor_id: str,
) -> StartedRound:
    now = _utc_now()
    await _enforce_start_quota(db, actor_type=actor_type, actor_id=actor_id, now=now)

    stmt = select(Question).order_by(func.random()).limit(ROUND_QUESTION_COUNT)
    result = await db.execute(stmt)
    questions = list(result.scalars().all())

    if len(questions) < ROUND_QUESTION_COUNT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"At least {ROUND_QUESTION_COUNT} questions are required to start a round.",
        )

    token = _sign_round_payload(
        {
            "actor_type": actor_type,
            "actor_id": actor_id,
            "started_at": now.isoformat(),
            "question_ids": [q.id for q in questions],
        }
    )

    return StartedRound(
        round_token=token,
        started_at=now,
        expires_at=now + timedelta(seconds=ROUND_TIME_LIMIT_SECONDS),
        time_limit_seconds=ROUND_TIME_LIMIT_SECONDS,
        questions=[
            QuestionPayload(id=q.id, prompt=q.prompt, options=list(q.options))
            for q in questions
        ],
    )


async def _record_completed_round_quota(
    db: AsyncSession,
    *,
    actor_type: Literal["guest", "user"],
    actor_id: str,
    now: datetime,
) -> bool:
    if actor_type == "guest":
        guest = await get_or_create_guest_session(db, actor_id)
        if guest.completed_round:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Guest round limit reached (1 round per guest session).",
            )
        guest.completed_round = True
        return True

    profile = await get_or_create_user_profile(db, actor_id)
    if profile.role == "admin":
        return False

    window_start = profile.window_started_at
    if window_start is not None and window_start.tzinfo is None:
        window_start = window_start.replace(tzinfo=timezone.utc)

    if window_start is None or (now - window_start) >= ROLLING_WINDOW:
        profile.window_started_at = now
        profile.daily_rounds_used = 1
        return True

    if profile.daily_rounds_used >= PLAYER_DAILY_ROUND_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Daily limit of 20 completed rounds reached for your active 24-hour window.",
        )

    profile.daily_rounds_used += 1
    return True


async def complete_quiz_round(
    db: AsyncSession,
    *,
    actor_type: Literal["guest", "user"],
    actor_id: str,
    round_token: str,
    answers: list[SubmittedAnswer],
) -> RoundResult:
    now = _utc_now()
    payload = _verify_round_payload(round_token)

    if payload.get("actor_type") != actor_type or payload.get("actor_id") != actor_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Round token does not match the current user or guest session.",
        )

    started_at = datetime.fromisoformat(payload["started_at"])
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)

    elapsed_seconds = (now - started_at).total_seconds()
    if elapsed_seconds > (ROUND_TIME_LIMIT_SECONDS + NETWORK_GRACE_SECONDS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Round exceeded the 30-second time limit and was not counted.",
        )

    expected_ids: list[int] = list(payload["question_ids"])
    if len(expected_ids) != ROUND_QUESTION_COUNT or len(answers) != ROUND_QUESTION_COUNT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You must submit answers for all {ROUND_QUESTION_COUNT} questions to complete a round.",
        )

    submitted_map: dict[int, int] = {}
    for ans in answers:
        if ans.question_id in submitted_map:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Duplicate question answer submitted.",
            )
        submitted_map[ans.question_id] = ans.selected_option_index

    if set(submitted_map.keys()) != set(expected_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Submitted answers do not match the questions in this active round.",
        )

    result = await db.execute(select(Question).where(Question.id.in_(expected_ids)))
    questions_by_id = {q.id: q for q in result.scalars().all()}

    score = 0
    for q_id in expected_ids:
        question = questions_by_id.get(q_id)
        if question is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question {q_id} no longer exists.",
            )
        selected = submitted_map[q_id]
        if selected is None:
            continue
        if selected < 0 or selected >= len(question.options):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid option index {selected} for question {q_id}.",
            )
        if selected == question.correct_option_index:
            score += 1

    quota_counted = await _record_completed_round_quota(
        db,
        actor_type=actor_type,
        actor_id=actor_id,
        now=now,
    )
    await db.commit()

    return RoundResult(
        score=score,
        total=ROUND_QUESTION_COUNT,
        elapsed_seconds=round(elapsed_seconds, 2),
        quota_counted=quota_counted,
    )