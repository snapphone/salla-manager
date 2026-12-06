"""Platform API key lifecycle management."""
from datetime import datetime, timezone
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import AuditLog, Store, User
from app.models.api_key import APIKey
from app.services.api_keys import generate_api_key
from app.services.authorization import require_permission, require_store_access

router = APIRouter(prefix="/api-keys", tags=["API key management"])
ALLOWED_SCOPES = {"stores.read", "products.read", "inventory.read", "orders.read", "customers.read", "analytics.read"}

class APIKeyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    scopes: list[str] = Field(min_length=1)
    store_ids: list[UUID] = Field(min_length=1, max_length=100)
    expires_at: datetime | None = None

class APIKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    description: str | None
    key_prefix: str
    scopes: list[str]
    store_ids: list[str]
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime

def _authorize(db: Session, actor: User) -> None:
    require_permission(db, user=actor, permission_key="api_keys.manage")

def _audit(db: Session, actor: User, request: Request, action: str, key: APIKey) -> None:
    db.add(AuditLog(
        actor_user_id=actor.id, action=action, resource_type="api_key",
        resource_id=str(key.id),
        details={"name": key.name, "key_prefix": key.key_prefix},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:1000] or None,
    ))

@router.get("", response_model=list[APIKeyOut])
def list_api_keys(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _authorize(db, actor)
    return list(db.scalars(select(APIKey).order_by(APIKey.created_at.desc())).all())

@router.post("", status_code=status.HTTP_201_CREATED)
def create_api_key(payload: APIKeyCreate, request: Request,
                   actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _authorize(db, actor)
    invalid = sorted(set(payload.scopes) - ALLOWED_SCOPES)
    if invalid:
        raise HTTPException(status_code=422, detail={"unsupported_scopes": invalid})
    if payload.expires_at is not None:
        expiry = payload.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            raise HTTPException(status_code=422, detail="Expiration must be in the future")
    store_ids = [str(item) for item in dict.fromkeys(payload.store_ids)]
    for store_id in payload.store_ids:
        require_store_access(db, user=actor, store_id=store_id)
    if store_ids:
        found = set(db.scalars(select(Store.id).where(Store.id.in_([UUID(x) for x in store_ids]), Store.is_active.is_(True))).all())
        if found != {UUID(x) for x in store_ids}:
            raise HTTPException(status_code=422, detail="One or more stores are invalid or inactive")
    raw, prefix, digest = generate_api_key()
    record = APIKey(name=payload.name.strip(), description=payload.description,
                    key_prefix=prefix, key_hash=digest, scopes=sorted(set(payload.scopes)),
                    store_ids=store_ids, created_by_user_id=actor.id, expires_at=payload.expires_at)
    db.add(record)
    db.flush()
    _audit(db, actor, request, "api_key.created", record)
    db.commit()
    db.refresh(record)
    return {"key": raw, "api_key": APIKeyOut.model_validate(record).model_dump(mode="json")}

@router.post("/{key_id}/revoke", response_model=APIKeyOut)
def revoke_api_key(key_id: UUID, request: Request,
                   actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _authorize(db, actor)
    record = db.get(APIKey, key_id)
    if record is None:
        raise HTTPException(status_code=404, detail="API key not found")
    if record.revoked_at is None:
        record.revoked_at = datetime.now(timezone.utc)
        _audit(db, actor, request, "api_key.revoked", record)
        db.commit()
        db.refresh(record)
    return record

@router.post("/{key_id}/rotate", status_code=status.HTTP_201_CREATED)
def rotate_api_key(key_id: UUID, request: Request,
                   actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _authorize(db, actor)
    old = db.get(APIKey, key_id)
    if old is None:
        raise HTTPException(status_code=404, detail="API key not found")
    if old.revoked_at is not None:
        raise HTTPException(status_code=409, detail="Revoked API keys cannot be rotated")
    raw, prefix, digest = generate_api_key()
    replacement = APIKey(name=old.name, description=old.description, key_prefix=prefix,
                         key_hash=digest, scopes=list(old.scopes), store_ids=list(old.store_ids),
                         created_by_user_id=actor.id, expires_at=old.expires_at)
    old.revoked_at = datetime.now(timezone.utc)
    db.add(replacement)
    db.flush()
    _audit(db, actor, request, "api_key.rotated", old)
    _audit(db, actor, request, "api_key.created_by_rotation", replacement)
    db.commit()
    db.refresh(replacement)
    return {"key": raw, "api_key": APIKeyOut.model_validate(replacement).model_dump(mode="json")}
