from __future__ import annotations

import math
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Question


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class QuestionDraft(BaseModel):
    prompt: str = Field(..., description="Clear South African trivia question prompt.")
    options: list[str] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Exactly four plausible answer choices.",
    )
    correct_option_index: int = Field(
        ...,
        ge=0,
        le=3,
        description="0-based index of the single correct option in options.",
    )
    explanation: str = Field(
        ...,
        description="Brief factual explanation verifying the South African trivia answer.",
    )


class DraftChatResponse(BaseModel):
    assistant_message: str = Field(
        ...,
        description="Helpful reply to the admin explaining the drafted or revised question.",
    )
    draft: QuestionDraft


class SimilarQuestionMatch(BaseModel):
    id: int
    prompt: str
    options: list[str]
    correct_option_index: int
    similarity: float


class DuplicateAssessment(BaseModel):
    is_duplicate: bool = Field(
        ...,
        description="True if any existing question tests the same trivia fact or heavily overlaps.",
    )
    similar_question_id: int | None = Field(
        default=None,
        description="ID of the closest conflicting existing question, if any.",
    )
    reason: str = Field(
        ...,
        description="Short explanation for the admin about overlap or factual concerns.",
    )


def get_chat_llm() -> ChatGoogleGenerativeAI:
    if not settings.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY is not configured.")
    return ChatGoogleGenerativeAI(
        model=settings.gemini_chat_model,
        google_api_key=settings.google_api_key,
        temperature=0.3,
    )


def get_embeddings_model() -> GoogleGenerativeAIEmbeddings:
    if not settings.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY is not configured.")
    return GoogleGenerativeAIEmbeddings(
        model=settings.gemini_embedding_model,
        google_api_key=settings.google_api_key,
        output_dimensionality=settings.gemini_embedding_dimensions,
    )


async def embed_question_prompt(prompt: str) -> list[float]:
    embeddings = get_embeddings_model()
    return await embeddings.aembed_query(prompt.strip())


async def generate_or_refine_draft(
    messages: list[ChatTurn],
    current_draft: QuestionDraft | None = None,
) -> DraftChatResponse:
    llm = get_chat_llm().with_structured_output(DraftChatResponse)

    system_prompt = (
        "You are an editorial assistant helping an admin create accurate, engaging "
        "South African trivia questions for Southagame. Always produce exactly 4 distinct "
        "options, one unambiguous correct_option_index (0-3), and concise South African context."
    )
    lc_messages: list[SystemMessage | HumanMessage | AIMessage] = [
        SystemMessage(content=system_prompt)
    ]

    if current_draft is not None:
        lc_messages.append(
            SystemMessage(
                content=f"Current question draft JSON:\n{current_draft.model_dump_json()}"
            )
        )

    for turn in messages:
        if turn.role == "user":
            lc_messages.append(HumanMessage(content=turn.content))
        else:
            lc_messages.append(AIMessage(content=turn.content))

    return await llm.ainvoke(lc_messages)


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return round(dot / (norm_a * norm_b), 4)


async def find_similar_questions(
    db: AsyncSession,
    candidate_embedding: list[float],
    limit: int = 5,
) -> list[SimilarQuestionMatch]:
    dialect_name = db.bind.dialect.name if db.bind is not None else ""

    if dialect_name == "postgresql":
        distance_expr = Question.embedding.cosine_distance(candidate_embedding)
        stmt = (
            select(Question, distance_expr.label("distance"))
            .where(Question.embedding.is_not(None))
            .order_by(distance_expr.asc())
            .limit(limit)
        )
        rows = (await db.execute(stmt)).all()
        return [
            SimilarQuestionMatch(
                id=question.id,
                prompt=question.prompt,
                options=question.options,
                correct_option_index=question.correct_option_index,
                similarity=round(max(0.0, 1.0 - float(distance)), 4),
            )
            for question, distance in rows
        ]

    # Fallback for SQLite unit tests where pgvector is stored as JSON
    result = await db.execute(select(Question).where(Question.embedding.is_not(None)))
    scored: list[SimilarQuestionMatch] = []
    for question in result.scalars().all():
        if not question.embedding:
            continue
        sim = _cosine_similarity(candidate_embedding, list(question.embedding))
        scored.append(
            SimilarQuestionMatch(
                id=question.id,
                prompt=question.prompt,
                options=question.options,
                correct_option_index=question.correct_option_index,
                similarity=sim,
            )
        )
    scored.sort(key=lambda item: item.similarity, reverse=True)
    return scored[:limit]


async def evaluate_duplicate_risk(
    draft: QuestionDraft,
    similar_questions: list[SimilarQuestionMatch],
) -> DuplicateAssessment:
    if not similar_questions:
        return DuplicateAssessment(
            is_duplicate=False,
            similar_question_id=None,
            reason="No existing embedded questions found to compare against.",
        )

    llm = get_chat_llm().with_structured_output(DuplicateAssessment)
    existing_summary = "\n".join(
        f"- ID {q.id} (similarity={q.similarity}): {q.prompt} | Answer: {q.options[q.correct_option_index]}"
        for q in similar_questions
    )
    prompt = (
        "Compare the candidate South African trivia question against the closest existing "
        "questions in the database.\n\n"
        f"Candidate Question: {draft.prompt}\n"
        f"Candidate Options: {draft.options}\n"
        f"Candidate Answer: {draft.options[draft.correct_option_index]}\n\n"
        f"Closest Existing Questions:\n{existing_summary}\n\n"
        "Flag is_duplicate=True if an existing question asks the same core trivia fact "
        "even if phrased differently, or if it would feel repetitive in the same quiz."
    )
    return await llm.ainvoke([HumanMessage(content=prompt)])