"""Store management APIs with enforced per-store authorization."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import AuditLog, OAuthCredential, Store, StoreConnection, StoreSetting, User, UserStoreAccess
from app.schemas.store import StoreCreate, StoreOut, StoreSettingUpsert, StoreUpdate
from app.services.authorization import require_store_permission, require_permission

router = APIRouter(prefix="/stores", tags=["stores"])

_SENSITIVE_SETTING_KEYS = {
    "token", "access_token", "refresh_token", "oauth_token",
    "secret", "client_secret", "password", "api_key",
    "authorization", "private_key", "encryption_key",
    "accesstoken", "refreshtoken", "oauthtoken", "clientsecret",
    "apikey", "privatekey", "encryptionkey",
}


def _contains_sensitive_setting(value: object) -> bool:
    if isinstance(value, dict):
        for key, nested in value.items():
            normalized = str(key).strip().lower().replace("-", "_")
            compact = normalized.replace("_", "")
            if normalized in _SENSITIVE_SETTING_KEYS or compact in _SENSITIVE_SETTING_KEYS or any(
                normalized.endswith(suffix) or compact.endswith(suffix.replace("_", ""))
                for suffix in ("_token", "_secret", "_password", "_api_key", "_private_key")
            ):
                return True
            if _contains_sensitive_setting(nested):
                return True
    elif isinstance(value, list):
        return any(_contains_sensitive_setting(item) for item in value)
    return False


def _audit(db: Session, *, actor: User, request: Request, store_id: UUID,
           action: str, details: dict) -> None:
    db.add(AuditLog(
        actor_user_id=actor.id,
        store_id=store_id,
        action=action,
        resource_type="store",
        resource_id=str(store_id),
        details=details,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:1000] or None,
    ))


def _get_authorized_store(
    db: Session,
    user: User,
    store_id: UUID,
    permission: str,
    *,
    allow_inactive: bool = False,
) -> Store:
    require_store_permission(
        db,
        user=user,
        store_id=store_id,
        permission_key=permission,
        allow_inactive=allow_inactive,
    )
    store = db.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="Store not found")
    return store


@router.get("", response_model=list[StoreOut])
def list_stores(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Store]:
    require_permission(db, user=user, permission_key="stores.read")
    statement = select(Store).order_by(Store.name)
    api_key_store_ids = getattr(user, "_api_key_store_ids", None)
    if api_key_store_ids is not None:
        if not api_key_store_ids:
            return []
        statement = statement.where(Store.id.in_(list(api_key_store_ids)))
    elif not user.is_platform_admin:
        statement = statement.join(
            UserStoreAccess, UserStoreAccess.store_id == Store.id
        ).where(UserStoreAccess.user_id == user.id)
    return list(db.scalars(statement).unique().all())


@router.post("", response_model=StoreOut, status_code=status.HTTP_201_CREATED)
def create_store(
    payload: StoreCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Store:
    require_permission(db, user=user, permission_key="stores.manage")
    store = Store(
        name=payload.name.strip(),
        salla_store_id=payload.salla_store_id.strip() if payload.salla_store_id else None,
        domain=payload.domain.strip().lower() if payload.domain else None,
        currency_code=payload.currency_code,
        is_active=True,
    )
    db.add(store)
    try:
        db.flush()
        if not user.is_platform_admin:
            db.add(UserStoreAccess(user_id=user.id, store_id=store.id))
        _audit(db, actor=user, request=request, store_id=store.id,
               action="stores.created", details={"name": store.name})
        db.commit()
        db.refresh(store)
        return store
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Salla store ID is already registered") from None


@router.get("/{store_id}", response_model=StoreOut)
def get_store(
    store_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Store:
    # Allow assigned managers to inspect inactive stores so they can reactivate them.
    # Store operations remain hidden for inactive stores through their own endpoints.
    return _get_authorized_store(
        db, user, store_id, "stores.read", allow_inactive=True
    )


@router.patch("/{store_id}", response_model=StoreOut)
def update_store(
    store_id: UUID,
    payload: StoreUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Store:
    # Managers must be able to reactivate a store they are assigned to.
    # All other endpoints continue hiding inactive stores by default.
    store = _get_authorized_store(
        db, user, store_id, "stores.manage", allow_inactive=True
    )
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return store
    for key, value in changes.items():
        if value is not None:
            setattr(store, key, value.strip().lower() if key == "domain" and value else
                    value.strip() if key == "name" else value)
    _audit(db, actor=user, request=request, store_id=store.id,
           action="stores.updated", details={"changed_fields": sorted(changes)})
    db.commit()
    db.refresh(store)
    return store


@router.get("/{store_id}/settings")
def list_store_settings(
    store_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _get_authorized_store(db, user, store_id, "stores.read")
    rows = db.scalars(
        select(StoreSetting).where(StoreSetting.store_id == store_id).order_by(StoreSetting.key)
    ).all()
    return {"store_id": str(store_id), "settings": {row.key: row.value for row in rows}}


@router.put("/{store_id}/settings/{key}")
def upsert_store_setting(
    store_id: UUID,
    key: str,
    payload: StoreSettingUpsert,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _get_authorized_store(db, user, store_id, "settings.manage")
    normalized_key = key.strip()
    if not normalized_key or len(normalized_key) > 120:
        raise HTTPException(status_code=422, detail="Setting key must be 1-120 characters")
    if _contains_sensitive_setting({"key": normalized_key, "value": payload.value}):
        raise HTTPException(
            status_code=422,
            detail="Secrets and credentials must use the encrypted credential storage, not store settings",
        )
    row = db.scalar(
        select(StoreSetting).where(
            StoreSetting.store_id == store_id, StoreSetting.key == normalized_key
        )
    )
    if row is None:
        row = StoreSetting(store_id=store_id, key=normalized_key, value=payload.value)
        db.add(row)
    else:
        row.value = payload.value
    _audit(db, actor=user, request=request, store_id=store_id,
           action="stores.setting_updated", details={"key": normalized_key})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Setting was modified concurrently") from None
    return {"store_id": str(store_id), "key": normalized_key, "value": payload.value}



@router.get("/{store_id}/connection")
def get_store_connection(
    store_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _get_authorized_store(
        db, user, store_id, "stores.read", allow_inactive=True
    )
    connection = db.scalar(
        select(StoreConnection).where(
            StoreConnection.store_id == store_id,
            StoreConnection.provider == "salla",
        )
    )
    if connection is None:
        return {"store_id": str(store_id), "connected": False, "status": "not_connected"}
    credential = db.scalar(
        select(OAuthCredential).where(OAuthCredential.connection_id == connection.id)
    )
    is_connected = credential is not None and connection.status == "connected"
    display_status = connection.status
    if credential is None and connection.status == "connected":
        display_status = "reauthorization_required"
    return {
        "store_id": str(store_id),
        "connection_id": str(connection.id),
        "provider": connection.provider,
        "external_account_id": connection.external_account_id,
        "status": display_status,
        "connected": is_connected,
        "granted_scopes": connection.granted_scopes or [],
        "access_token_expires_at": (
            credential.access_token_expires_at.isoformat()
            if credential and credential.access_token_expires_at else None
        ),
    }
