from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_admin_user
from app.db.models import Question
from app.db.session import get_db
from app.services.question_ai_service import (
    ChatTurn,
    DuplicateAssessment,
    QuestionDraft,
    SimilarQuestionMatch,
    embed_question_prompt,
    evaluate_duplicate_risk,
    find_similar_questions,
    generate_or_refine_draft,
)

router = APIRouter(
    prefix="/admin/questions",
    tags=["admin-questions"],
    dependencies=[Depends(require_admin_user)],
)


class AdminDraftRequest(BaseModel):
    messages: list[ChatTurn] = Field(..., min_length=1)
    current_draft: QuestionDraft | None = None


class AdminDraftResponse(BaseModel):
    assistant_message: str
    draft: QuestionDraft
    similar_questions: list[SimilarQuestionMatch]
    duplicate_assessment: DuplicateAssessment


class ApproveQuestionRequest(BaseModel):
    prompt: str = Field(..., min_length=5, max_length=1000)
    options: list[str] = Field(..., min_length=4, max_length=4)
    correct_option_index: int = Field(..., ge=0, le=3)

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Prompt cannot be empty.")
        return cleaned

    @field_validator("options")
    @classmethod
    def validate_options(cls, value: list[str]) -> list[str]:
        cleaned = [opt.strip() for opt in value]
        if any(not opt for opt in cleaned):
            raise ValueError("All four options must be non-empty.")
        if len(set(cleaned)) != 4:
            raise ValueError("All four options must be distinct.")
        return cleaned


class ApprovedQuestionResponse(BaseModel):
    id: int
    prompt: str
    options: list[str]
    correct_option_index: int
    has_embedding: bool


@router.post("/draft", response_model=AdminDraftResponse)
async def draft_admin_question(
    payload: AdminDraftRequest,
    db: AsyncSession = Depends(get_db),
) -> AdminDraftResponse:
    try:
        chat_result = await generate_or_refine_draft(
            messages=payload.messages,
            current_draft=payload.current_draft,
        )
        candidate_embedding = await embed_question_prompt(chat_result.draft.prompt)
        similar_questions = await find_similar_questions(
            db=db,
            candidate_embedding=candidate_embedding,
            limit=5,
        )
        duplicate_assessment = await evaluate_duplicate_risk(
            draft=chat_result.draft,
            similar_questions=similar_questions,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return AdminDraftResponse(
        assistant_message=chat_result.assistant_message,
        draft=chat_result.draft,
        similar_questions=similar_questions,
        duplicate_assessment=duplicate_assessment,
    )


@router.post("", response_model=ApprovedQuestionResponse, status_code=status.HTTP_201_CREATED)
async def approve_and_ingest_question(
    payload: ApproveQuestionRequest,
    db: AsyncSession = Depends(get_db),
) -> ApprovedQuestionResponse:
    try:
        embedding = await embed_question_prompt(payload.prompt)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    question = Question(
        prompt=payload.prompt,
        options=payload.options,
        correct_option_index=payload.correct_option_index,
        embedding=embedding,
    )
    db.add(question)
    await db.commit()
    await db.refresh(question)

    return ApprovedQuestionResponse(
        id=question.id,
        prompt=question.prompt,
        options=question.options,
        correct_option_index=question.correct_option_index,
        has_embedding=question.embedding is not None,
    )