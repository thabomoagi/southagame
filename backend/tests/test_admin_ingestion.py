from __future__ import annotations

from collections.abc import AsyncGenerator
import pytest
from httpx import ASGITransport, AsyncClient
from pgvector.sqlalchemy import Vector
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

from app.api import admin as admin_api
from app.core.auth import get_optional_auth_user_id
from app.db.models import Base, Question, UserProfile
from app.db.session import get_db
from app.main import app
from app.services.question_ai_service import (
    DraftChatResponse,
    DuplicateAssessment,
    QuestionDraft,
)


@compiles(Vector, "sqlite")
def _compile_vector_sqlite(element, compiler, **kw):
    return "JSON"


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        session.add_all(
            [
                UserProfile(auth_user_id="admin_1", role="admin", daily_rounds_used=0),
                UserProfile(auth_user_id="player_1", role="player", daily_rounds_used=0),
                Question(
                    prompt="Which South African city is home to Table Mountain?",
                    options=["Cape Town", "Durban", "Pretoria", "Bloemfontein"],
                    correct_option_index=0,
                    embedding=[1.0, 0.0, 0.0],
                ),
            ]
        )
        await session.commit()
        yield session

    await engine.dispose()


@pytest.fixture
async def api_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_admin_draft_rejects_unauthenticated_and_non_admin(
    api_client: AsyncClient,
):
    payload = {
        "messages": [{"role": "user", "content": "Create a question about Kruger National Park."}]
    }

    unauth_res = await api_client.post("/admin/questions/draft", json=payload)
    assert unauth_res.status_code == 401

    app.dependency_overrides[get_optional_auth_user_id] = lambda: "player_1"
    player_res = await api_client.post("/admin/questions/draft", json=payload)
    assert player_res.status_code == 403


@pytest.mark.anyio
async def test_admin_draft_returns_preview_and_similar_without_saving(
    api_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    app.dependency_overrides[get_optional_auth_user_id] = lambda: "admin_1"

    async def _fake_generate_or_refine_draft(messages, current_draft=None):
        return DraftChatResponse(
            assistant_message="Drafted a question on Cape Town's landmark.",
            draft=QuestionDraft(
                prompt="Which landmark overlooks Cape Town?",
                options=["Table Mountain", "uShaka Marine World", "Voortrekker Monument", "Sun City"],
                correct_option_index=0,
                explanation="Table Mountain rises directly above Cape Town.",
            ),
        )

    async def _fake_embed_question_prompt(prompt: str) -> list[float]:
        return [0.99, 0.01, 0.0]

    async def _fake_evaluate_duplicate_risk(draft, similar_questions):
        return DuplicateAssessment(
            is_duplicate=True,
            similar_question_id=similar_questions[0].id if similar_questions else None,
            reason="Overlaps closely with existing Table Mountain trivia.",
        )

    monkeypatch.setattr(admin_api, "generate_or_refine_draft", _fake_generate_or_refine_draft)
    monkeypatch.setattr(admin_api, "embed_question_prompt", _fake_embed_question_prompt)
    monkeypatch.setattr(admin_api, "evaluate_duplicate_risk", _fake_evaluate_duplicate_risk)

    res = await api_client.post(
        "/admin/questions/draft",
        json={"messages": [{"role": "user", "content": "Draft a Cape Town question."}]},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["draft"]["prompt"] == "Which landmark overlooks Cape Town?"
    assert data["duplicate_assessment"]["is_duplicate"] is True
    assert len(data["similar_questions"]) == 1
    assert data["similar_questions"][0]["similarity"] > 0.9

    # Confirm draft mode did not insert a new Question row
    questions = (await db_session.execute(select(Question))).scalars().all()
    assert len(questions) == 1


@pytest.mark.anyio
async def test_admin_approve_ingests_question_into_db(
    api_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    app.dependency_overrides[get_optional_auth_user_id] = lambda: "admin_1"

    async def _fake_embed_question_prompt(prompt: str) -> list[float]:
        return [0.1, 0.9, 0.0]

    monkeypatch.setattr(admin_api, "embed_question_prompt", _fake_embed_question_prompt)

    res = await api_client.post(
        "//admin/questions",
        json={
            "prompt": "Which South African province is famous for the Kruger National Park?",
            "options": ["Mpumalanga", "Northern Cape", "North West", "Free State"],
            "correct_option_index": 0,
        },
    )
    assert res.status_code == 201
    created = res.json()
    assert created["has_embedding"] is True

    questions = (await db_session.execute(select(Question))).scalars().all()
    assert len(questions) == 2
    saved = [q for q in questions if q.id == created["id"]][0]
    assert saved.prompt == "Which South African province is famous for the Kruger National Park?"
    assert saved.embedding == [0.1, 0.9, 0.0]