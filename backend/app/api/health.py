from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector';")
        )
        vector_version = result.scalar_one_or_none()
        if not vector_version:
            raise HTTPException(status_code=503, detail="pgvector extension not enabled")
        return {
            "status": "ok",
            "database": "connected",
            "pgvector": vector_version,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database check failed: {exc}")