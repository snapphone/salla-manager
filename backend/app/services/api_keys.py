"""API key primitives. Raw secrets are returned once and never persisted."""
import hashlib
import secrets
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.api_key import APIKey

KEY_PREFIX = "sm_live_"

def generate_api_key() -> tuple[str, str, str]:
    secret = KEY_PREFIX + secrets.token_urlsafe(36)
    prefix = secret[:16]
    digest = hashlib.sha256(secret.encode("utf-8")).hexdigest()
    return secret, prefix, digest

def hash_api_key(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()

def authenticate_api_key(db: Session, secret: str) -> APIKey:
    if not secret or len(secret) > 200:
        raise HTTPException(status_code=401, detail="Invalid API key")
    record = db.scalar(select(APIKey).where(APIKey.key_hash == hash_api_key(secret)))
    now = datetime.now(timezone.utc)
    if record is None or record.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Invalid API key")
    expiry = record.expires_at
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry is not None and expiry <= now:
        raise HTTPException(status_code=401, detail="API key expired")
    record.last_used_at = now
    db.commit()
    return record
