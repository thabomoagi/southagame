from __future__ import annotations

from datetime import datetime, timedelta, timezone
import pytest
from fastapi import Header
from httpx import ASGITransport, AsyncClient
from sqlalchemy import JSON, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.auth import get_optional_auth_user_id
from app.db.models import Base
from app.db.models import Question, UserProfile
from app.db.session import get_db
from app.main import app
from app.services import quiz_service


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    # Map Postgres JSONB / pgvector columns to SQLite-compatible types for in-memory tests
    @event.listens_for(Base.metadata, "before_create")
    def _adapt_sqlite_types(target, connection, **kw):
        for table in target.tables.values():
            for col in table.columns:
                type_name = col.type.__class__.__name__.lower()
                if type_name == "jsonb":
                    col.type = JSON()
                elif type_name == "vector":
                    col.type = JSON()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        for i in range(1, 7):
            session.add(
                Question(
                    prompt=f"Sample question {i}?",
                    options=["A", "B", "C", "D"],
                    correct_option_index=0,
                    embedding=None,
                )
            )
        await session.commit()
        yield session

    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession):
    async def _override_get_db():
        yield db_session

    async def _override_auth_user_id(
        x_auth_user_id: str | None = Header(default=None),
    ) -> str | None:
        return x_auth_user_id

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_optional_auth_user_id] = _override_auth_user_id
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_guest_limited_to_one_completed_round(client: AsyncClient):
    # Start and complete first guest round
    start_res = await client.post("/rounds/start")
    assert start_res.status_code == 200
    data = start_res.json()
    assert len(data["questions"]) == 5

    answers = [
        {"question_id": q["id"], "selected_option_index": 0}
        for q in data["questions"]
    ]
    complete_res = await client.post(
        "/rounds/complete",
        json={"round_token": data["round_token"], "answers": answers},
    )
    assert complete_res.status_code == 200
    body = complete_res.json()
    assert body["score"] == 5
    assert body["total"] == 5
    assert body["quota_counted"] is True

    # Second round for the same guest cookie must be blocked
    second_start = await client.post("/rounds/start")
    assert second_start.status_code == 403


@pytest.mark.anyio
async def test_unanswered_questions_are_counted_as_incorrect(client: AsyncClient):
    start_res = await client.post("/rounds/start")
    assert start_res.status_code == 200
    data = start_res.json()

    answers = [
        {
            "question_id": question["id"],
            "selected_option_index": 0 if index == 0 else None,
        }
        for index, question in enumerate(data["questions"])
    ]
    complete_res = await client.post(
        "/rounds/complete",
        json={"round_token": data["round_token"], "answers": answers},
    )

    assert complete_res.status_code == 200
    assert complete_res.json()["score"] == 1
    assert complete_res.json()["total"] == 5


@pytest.mark.anyio
async def test_expired_round_rejected_and_does_not_burn_guest_quota(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    base_time = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(quiz_service, "_utc_now", lambda: base_time)

    start_res = await client.post("/rounds/start")
    assert start_res.status_code == 200
    data = start_res.json()

    # Jump 35 seconds ahead (past 30s limit + 3s grace buffer)
    monkeypatch.setattr(
        quiz_service,
        "_utc_now",
        lambda: base_time + timedelta(seconds=35),
    )

    answers = [
        {"question_id": q["id"], "selected_option_index": 0}
        for q in data["questions"]
    ]
    late_res = await client.post(
        "/rounds/complete",
        json={"round_token": data["round_token"], "answers": answers},
    )
    assert late_res.status_code == 400

    # Guest should still be allowed to start a new round since the late one did not complete
    retry_start = await client.post("/rounds/start")
    assert retry_start.status_code == 200


@pytest.mark.anyio
async def test_player_rolling_24h_20_round_limit_and_reset(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    current_time = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(quiz_service, "_utc_now", lambda: current_time)
    headers = {"X-Auth-User-Id": "user_player_1"}

    # Complete 20 rounds within the 24h window
    for _ in range(20):
        start_res = await client.post("/rounds/start", headers=headers)
        assert start_res.status_code == 200
        data = start_res.json()
        answers = [
            {"question_id": q["id"], "selected_option_index": 0}
            for q in data["questions"]
        ]
        comp_res = await client.post(
            "/rounds/complete",
            headers=headers,
            json={"round_token": data["round_token"], "answers": answers},
        )
        assert comp_res.status_code == 200

    # 21st round inside the same 24h window must return 429
    blocked_res = await client.post("/rounds/start", headers=headers)
    assert blocked_res.status_code == 429

    # Advance past 24 hours -> rolling window resets
    current_time = current_time + timedelta(hours=24, minutes=1)
    monkeypatch.setattr(quiz_service, "_utc_now", lambda: current_time)

    reset_res = await client.post("/rounds/start", headers=headers)
    assert reset_res.status_code == 200


@pytest.mark.anyio
async def test_admin_bypasses_daily_round_limit(
    client: AsyncClient,
    db_session: AsyncSession,
):
    db_session.add(
        UserProfile(
            auth_user_id="user_admin_1",
            role="admin",
            daily_rounds_used=0,
            window_started_at=None,
        )
    )
    await db_session.commit()

    headers = {"X-Auth-User-Id": "user_admin_1"}
    for _ in range(22):
        start_res = await client.post("/rounds/start", headers=headers)
        assert start_res.status_code == 200
        data = start_res.json()
        answers = [
            {"question_id": q["id"], "selected_option_index": 0}
            for q in data["questions"]
        ]
        comp_res = await client.post(
            "/rounds/complete",
            headers=headers,
            json={"round_token": data["round_token"], "answers": answers},
        )
        assert comp_res.status_code == 200
        assert comp_res.json()["quota_counted"] is False