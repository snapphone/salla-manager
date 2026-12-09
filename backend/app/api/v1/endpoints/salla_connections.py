"""Secure lifecycle actions for Salla merchant connections.

Salla's published-app flow uses Easy Mode: merchants install/re-authorize the
app and Salla delivers fresh credentials through the signed app.store.authorize
webhook. Local disconnect deliberately does not claim to uninstall the app in
the merchant's Salla dashboard.
"""
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models import AuditLog, OAuthCredential, Store, StoreConnection, User
from app.services.authorization import require_store_permission

router = APIRouter(prefix="/stores", tags=["Salla connection lifecycle"])


def _authorized_store(db: Session, user: User, store_id: UUID) -> Store:
    require_store_permission(
        db,
        user=user,
        store_id=store_id,
        permission_key="stores.manage",
        allow_inactive=True,
    )
    store = db.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="Store not found")
    return store


def _audit(
    db: Session,
    *,
    request: Request,
    user: User,
    store: Store,
    action: str,
    details: dict,
) -> None:
    db.add(AuditLog(
        actor_user_id=user.id,
        store_id=store.id,
        action=action,
        resource_type="store_connection",
        resource_id=str(store.id),
        details=details,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:1000] or None,
    ))


@router.post("/{store_id}/reauthorize")
def start_salla_reauthorization(
    store_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return Salla's official app-install URL; credentials arrive by webhook."""
    store = _authorized_store(db, user, store_id)
    if not store.salla_store_id:
        raise HTTPException(
            status_code=409,
            detail="A Salla merchant ID is required before reauthorization",
        )
    if not settings.salla_app_id:
        raise HTTPException(
            status_code=503,
            detail="Salla app ID is not configured on the server",
        )

    connection = db.scalar(
        select(StoreConnection).where(
            StoreConnection.store_id == store.id,
            StoreConnection.provider == "salla",
        ).with_for_update()
    )
    if connection is None:
        connection = StoreConnection(
            store_id=store.id,
            provider="salla",
            external_account_id=store.salla_store_id,
            status="pending",
            granted_scopes=[],
        )
        db.add(connection)
        db.flush()

    _audit(
        db,
        request=request,
        user=user,
        store=store,
        action="salla.reauthorization_started",
        details={"provider": "salla", "flow": "easy_mode"},
    )
    db.commit()
    return {
        "store_id": str(store.id),
        "provider": "salla",
        "flow": "easy_mode",
        "authorization_url": (
            "https://s.salla.sa/apps/install/" + quote(settings.salla_app_id, safe="")
        ),
        "message": "Complete installation in Salla. Fresh credentials are saved only after the signed authorization webhook is verified.",
    }


@router.post("/{store_id}/disconnect")
def disconnect_salla_connection(
    store_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Disable local API access while retaining store and synchronized history.

    Salla's merchant-side app authorization is not revoked by deleting local
    credentials. The merchant must uninstall the app in Salla to revoke it
    there; app.uninstalled webhook handling finalizes that external lifecycle.
    """
    store = _authorized_store(db, user, store_id)
    connection = db.scalar(
        select(StoreConnection).where(
            StoreConnection.store_id == store.id,
            StoreConnection.provider == "salla",
        ).with_for_update()
    )
    removed_credentials = False
    if connection is not None:
        credential = db.scalar(
            select(OAuthCredential).where(
                OAuthCredential.connection_id == connection.id
            ).with_for_update()
        )
        if credential is not None:
            db.delete(credential)
            removed_credentials = True
        connection.status = "disconnected"

    _audit(
        db,
        request=request,
        user=user,
        store=store,
        action="salla.disconnected",
        details={
            "provider": "salla",
            "local_credentials_removed": removed_credentials,
            "merchant_uninstall_required": True,
        },
    )
    db.commit()
    return {
        "store_id": str(store.id),
        "connected": False,
        "status": "disconnected",
        "local_credentials_removed": removed_credentials,
        "merchant_uninstall_required": True,
        "message": "Local API access is disabled. To revoke the app's authorization in Salla, uninstall the app from the merchant's Salla dashboard.",
    }
