from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.services.auth_tokens import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_refresh_token,
)


def test_access_token_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "jwt_secret_key", SecretStr("x" * 64))
    user_id = uuid4()

    token = create_access_token(user_id)
    claims = decode_access_token(token)

    assert claims["sub"] == str(user_id)
    assert claims["typ"] == "access"
    assert claims["iss"] == settings.jwt_issuer
    assert claims["aud"] == settings.jwt_audience
    assert claims["exp"] > claims["iat"]


def test_access_token_rejects_wrong_signing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "jwt_secret_key", SecretStr("a" * 64))
    token = create_access_token(uuid4())
    monkeypatch.setattr(settings, "jwt_secret_key", SecretStr("b" * 64))

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


def test_access_token_fails_closed_without_configured_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "jwt_secret_key", None)

    with pytest.raises(RuntimeError, match="not configured"):
        create_access_token(uuid4())


def test_refresh_token_is_random_and_only_hash_is_persistable() -> None:
    first = create_refresh_token()
    second = create_refresh_token()

    assert first != second
    assert len(first) >= 64
    assert hash_refresh_token(first) != first
    assert hash_refresh_token(first) == hash_refresh_token(first)
    assert len(hash_refresh_token(first)) == 64
