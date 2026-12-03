"""Salla OAuth credential persistence and serialized refresh-token rotation."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import OAuthCredential, StoreConnection
from app.services.credential_encryption import decrypt_token, encrypt_token


def save_salla_tokens(
    db: Session,
    *,
    connection_id: UUID,
    access_token: str,
    refresh_token: str | None,
    expires_at: datetime,
    external_account_id: str | None = None,
) -> None:
    """Encrypt and persist tokens; callers must pass verified Salla OAuth data."""
    connection = db.scalar(
        select(StoreConnection).where(StoreConnection.id == connection_id).with_for_update()
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Store connection not found")
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    key_version = 1
    credential = db.scalar(
        select(OAuthCredential).where(
            OAuthCredential.connection_id == connection_id
        ).with_for_update()
    )
    encrypted_access = encrypt_token(
        access_token, connection_id=connection_id, token_type="access",
        key_version=key_version,
    )
    encrypted_refresh = (
        encrypt_token(
            refresh_token, connection_id=connection_id, token_type="refresh",
            key_version=key_version,
        ) if refresh_token else None
    )
    if credential is None:
        credential = OAuthCredential(
            connection_id=connection_id,
            encrypted_access_token=encrypted_access,
            encrypted_refresh_token=encrypted_refresh,
            access_token_expires_at=expires_at,
            encryption_key_version=key_version,
        )
        db.add(credential)
    else:
        credential.encrypted_access_token = encrypted_access
        credential.encrypted_refresh_token = encrypted_refresh
        credential.access_token_expires_at = expires_at
        credential.encryption_key_version = key_version
    connection.status = "connected"
    if external_account_id:
        connection.external_account_id = external_account_id
    db.flush()


def _token_payload(response: httpx.Response) -> dict:
    try:
        payload = response.json()
    except ValueError:
        raise HTTPException(status_code=502, detail="Salla OAuth returned invalid JSON") from None
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        payload = payload["data"]
    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail="Salla OAuth returned an invalid token response")
    return payload


def _expiry_from_payload(payload: dict, now: datetime) -> datetime:
    expires = payload.get("expires")
    if isinstance(expires, (int, float)):
        # Salla documents expires as a Unix timestamp.
        try:
            return datetime.fromtimestamp(expires, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            raise HTTPException(status_code=502, detail="Salla OAuth returned invalid token expiry") from None
    expires_in = payload.get("expires_in")
    if isinstance(expires_in, (int, float)) and expires_in > 0:
        return now + timedelta(seconds=expires_in)
    raise HTTPException(status_code=502, detail="Salla OAuth response omitted token expiry")


def refresh_salla_connection(db: Session, *, connection_id: UUID) -> str:
    """Return a usable access token, serializing only the refresh path.

    Salla refresh tokens are single-use. A connection row lock is acquired only
    when expiry is near, then expiry is rechecked after acquiring the lock so
    concurrent workers reuse the newly rotated access token.
    """
    connection = db.get(StoreConnection, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Store connection not found")
    credential = db.scalar(
        select(OAuthCredential).where(OAuthCredential.connection_id == connection_id)
    )
    if connection.status != "connected":
        raise HTTPException(status_code=409, detail="Store connection is not active")
    if credential is None:
        raise HTTPException(status_code=409, detail="Store connection has no OAuth credentials")

    now = datetime.now(timezone.utc)

    def _expiry(value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    expiry = _expiry(credential.access_token_expires_at)
    if expiry is not None and expiry > now + timedelta(minutes=2):
        return decrypt_token(
            credential.encrypted_access_token,
            connection_id=connection_id,
            token_type="access",
            key_version=credential.encryption_key_version,
        )

    connection = db.scalar(
        select(StoreConnection).where(StoreConnection.id == connection_id).with_for_update()
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Store connection not found")
    credential = db.scalar(
        select(OAuthCredential).where(
            OAuthCredential.connection_id == connection_id
        ).with_for_update()
    )
    if credential is None:
        raise HTTPException(status_code=409, detail="Store connection has no OAuth credentials")
    if connection.status != "connected":
        raise HTTPException(status_code=409, detail="Store connection requires reauthorization")

    now = datetime.now(timezone.utc)
    expiry = _expiry(credential.access_token_expires_at)
    if expiry is not None and expiry > now + timedelta(minutes=2):
        return decrypt_token(
            credential.encrypted_access_token,
            connection_id=connection_id,
            token_type="access",
            key_version=credential.encryption_key_version,
        )

    if not credential.encrypted_refresh_token:
        connection.status = "reauthorization_required"
        db.delete(credential)
        db.commit()
        raise HTTPException(status_code=409, detail="Store must be reauthorized")

    if not settings.salla_client_id or not settings.salla_client_secret:
        raise HTTPException(status_code=503, detail="Salla OAuth client credentials are not configured")

    refresh_token = decrypt_token(
        credential.encrypted_refresh_token,
        connection_id=connection_id,
        token_type="refresh",
        key_version=credential.encryption_key_version,
    )
    try:
        response = httpx.post(
            settings.salla_oauth_token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": settings.salla_client_id,
                "client_secret": settings.salla_client_secret.get_secret_value(),
            },
            headers={"Accept": "application/json"},
            timeout=httpx.Timeout(15.0, connect=5.0),
        )
    except httpx.HTTPError:
        db.rollback()
        raise HTTPException(status_code=502, detail="Unable to reach Salla OAuth service") from None

    if response.status_code >= 400:
        payload = {}
        try:
            payload = response.json()
        except ValueError:
            pass
        error = payload.get("error") if isinstance(payload, dict) else None
        if error == "invalid_grant":
            connection.status = "reauthorization_required"
            db.delete(credential)
            db.commit()
            raise HTTPException(status_code=409, detail="Salla refresh token is no longer valid")
        db.rollback()
        raise HTTPException(status_code=502, detail="Salla rejected the token refresh")

    try:
        payload = _token_payload(response)
    except HTTPException:
        connection.status = "reauthorization_required"
        db.delete(credential)
        db.commit()
        raise
    access_token = payload.get("access_token")
    rotated_refresh_token = payload.get("refresh_token")
    if not isinstance(access_token, str) or not access_token:
        connection.status = "reauthorization_required"
        db.delete(credential)
        db.commit()
        raise HTTPException(status_code=502, detail="Salla OAuth response omitted access token")
    if not isinstance(rotated_refresh_token, str) or not rotated_refresh_token:
        # The previous token is single-use and may already be invalid.
        connection.status = "reauthorization_required"
        db.delete(credential)
        db.commit()
        raise HTTPException(status_code=502, detail="Salla OAuth response omitted rotated refresh token")

    expires_at = _expiry_from_payload(payload, now)
    if expires_at <= now:
        connection.status = "reauthorization_required"
        db.delete(credential)
        db.commit()
        raise HTTPException(status_code=502, detail="Salla OAuth returned an expired access token")

    version = credential.encryption_key_version
    credential.encrypted_access_token = encrypt_token(
        access_token, connection_id=connection_id, token_type="access",
        key_version=version,
    )
    credential.encrypted_refresh_token = encrypt_token(
        rotated_refresh_token, connection_id=connection_id, token_type="refresh",
        key_version=version,
    )
    credential.access_token_expires_at = expires_at
    connection.status = "connected"
    db.commit()
    return access_token
