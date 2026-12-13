from __future__ import annotations

from functools import lru_cache
from urllib.parse import urlparse

import jwt
from fastapi import Depends, Header, HTTPException, status
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import UserProfile
from app.db.session import get_db


def _normalize_auth_urls(neon_auth_url: str) -> tuple[str, str]:
    base = neon_auth_url.rstrip("/")
    parsed = urlparse(base)
    origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else base
    jwks_url = f"{base}/.well-known/jwks.json"
    return jwks_url, origin


@lru_cache(maxsize=1)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=300)


async def get_optional_auth_user_id(
    authorization: str | None = Header(default=None),
) -> str | None:
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header format. Expected 'Bearer <token>'.",
        )

    if not settings.neon_auth_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="NEON_AUTH_URL is not configured on the server.",
        )

    jwks_url, origin = _normalize_auth_urls(settings.neon_auth_url)

    try:
        signing_key = _get_jwk_client(jwks_url).get_signing_key_from_jwt(token.strip())
        payload = jwt.decode(
            token.strip(),
            signing_key.key,
            algorithms=["RS256", "ES256", "EdDSA"],
            audience=origin,
            issuer=origin,
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    user_id = payload.get("sub") or payload.get("id")
    if not user_id or not isinstance(user_id, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing a valid user subject.",
        )

    return user_id


async def require_admin_user(
    user_id: str | None = Depends(get_optional_auth_user_id),
    db: AsyncSession = Depends(get_db),
) -> UserProfile:
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required for admin access.",
        )

    result = await db.execute(
        select(UserProfile).where(UserProfile.auth_user_id == user_id)
    )
    profile = result.scalar_one_or_none()
    if profile is None or profile.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )

    return profile