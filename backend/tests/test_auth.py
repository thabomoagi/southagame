from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
import jwt
from jwt import PyJWK
from jwt.algorithms import RSAAlgorithm

from app.core import auth as auth_module
from app.core.config import settings


@pytest.mark.anyio
async def test_missing_header_returns_none_for_guest():
    user_id = await auth_module.get_optional_auth_user_id(authorization=None)
    assert user_id is None


@pytest.mark.anyio
async def test_malformed_authorization_header_raises_401():
    with pytest.raises(HTTPException) as exc:
        await auth_module.get_optional_auth_user_id(authorization="Token abc123")
    assert exc.value.status_code == 401


@pytest.mark.anyio
async def test_missing_neon_auth_url_raises_503(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "neon_auth_url", None)
    with pytest.raises(HTTPException) as exc:
        await auth_module.get_optional_auth_user_id(authorization="Bearer fake.jwt.token")
    assert exc.value.status_code == 503


@pytest.mark.anyio
async def test_valid_and_expired_rs256_tokens(monkeypatch: pytest.MonkeyPatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    jwk_dict = json.loads(RSAAlgorithm.to_jwk(public_key))
    jwk_dict["kid"] = "test-kid-1"
    jwk = PyJWK(jwk_dict)

    auth_url = "https://auth.example.neon.tech/neondb/auth"
    monkeypatch.setattr(settings, "neon_auth_url", auth_url)
    auth_module._get_jwk_client.cache_clear()

    class _FakeJWKClient:
        def get_signing_key_from_jwt(self, token: str):
            class _Key:
                key = jwk.key

            return _Key()

    monkeypatch.setattr(auth_module, "_get_jwk_client", lambda jwks_url: _FakeJWKClient())

    now = datetime.now(timezone.utc)
    valid_token = jwt.encode(
        {
            "sub": "neon_user_42",
            "iss": "https://auth.example.neon.tech",
            "aud": "https://auth.example.neon.tech",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-kid-1"},
    )

    user_id = await auth_module.get_optional_auth_user_id(authorization=f"Bearer {valid_token}")
    assert user_id == "neon_user_42"

    expired_token = jwt.encode(
        {
            "sub": "neon_user_42",
            "iss": "https://auth.example.neon.tech",
            "aud": "https://auth.example.neon.tech",
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-kid-1"},
    )

    with pytest.raises(HTTPException) as exc:
        await auth_module.get_optional_auth_user_id(authorization=f"Bearer {expired_token}")
    assert exc.value.status_code == 401

@pytest.mark.anyio
async def test_invalid_signature_and_missing_subject_raise_401(monkeypatch: pytest.MonkeyPatch):
    signing_key_pair = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    wrong_key_pair = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk_dict = json.loads(RSAAlgorithm.to_jwk(signing_key_pair.public_key()))
    jwk = PyJWK(jwk_dict)

    monkeypatch.setattr(settings, "neon_auth_url", "https://auth.example.neon.tech/neondb/auth")

    class _FakeJWKClient:
        def get_signing_key_from_jwt(self, token: str):
            class _Key:
                key = jwk.key

            return _Key()

    monkeypatch.setattr(auth_module, "_get_jwk_client", lambda jwks_url: _FakeJWKClient())

    now = datetime.now(timezone.utc)
    bad_sig_token = jwt.encode(
        {
            "sub": "neon_user_42",
            "iss": "https://auth.example.neon.tech",
            "aud": "https://auth.example.neon.tech",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        wrong_key_pair,
        algorithm="RS256",
    )

    with pytest.raises(HTTPException) as exc_bad_sig:
        await auth_module.get_optional_auth_user_id(authorization=f"Bearer {bad_sig_token}")
    assert exc_bad_sig.value.status_code == 401

    no_sub_token = jwt.encode(
        {
            "iss": "https://auth.example.neon.tech",
            "aud": "https://auth.example.neon.tech",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        signing_key_pair,
        algorithm="RS256",
    )

    with pytest.raises(HTTPException) as exc_no_sub:
        await auth_module.get_optional_auth_user_id(authorization=f"Bearer {no_sub_token}")
    assert exc_no_sub.value.status_code == 401


@pytest.mark.anyio
async def test_quiz_endpoint_rejects_invalid_bearer_token(monkeypatch: pytest.MonkeyPatch):
    from httpx import ASGITransport, AsyncClient
    from app.main import app

    monkeypatch.setattr(settings, "neon_auth_url", "https://auth.example.neon.tech/neondb/auth")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/rounds/start",
            headers={"Authorization": "Bearer not-a-valid-jwt"},
        )

    assert response.status_code == 401