"""Salla Partner App webhook receiver.

The endpoint verifies the raw-body HMAC before parsing or trusting any payload.
App authorization tokens are encrypted and persisted immediately; event payloads
are idempotently recorded without retaining plaintext access/refresh tokens.
"""
import hashlib
import json
import logging
from datetime import datetime, timezone
from uuid import UUID

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.models import (
    AuditLog, OAuthCredential, Product, Store, StoreConnection, SyncJob, WebhookEvent,
)
from app.services.credential_encryption import decrypt_token
from app.services.salla_oauth import save_salla_tokens
from app.services.salla_webhook_security import verify_salla_signature
from app.api.v1.endpoints.auth import get_current_user
from app.models import User
from app.services.authorization import require_permission

router = APIRouter(prefix="/webhooks", tags=["Salla webhooks"])
MAX_WEBHOOK_BYTES = 1_048_576
logger = logging.getLogger(__name__)


def _effective_salla_scopes(granted_scopes: set[str]) -> set[str]:
    """Expand Salla read_write grants to include their read capability."""
    effective = set(granted_scopes)
    for scope in granted_scopes:
        if scope.endswith(".read_write"):
            effective.add(scope[:-len("_write")])
    return effective


def _merchant_id(payload: dict) -> str:
    merchant = payload.get("merchant")
    if not isinstance(merchant, (str, int)) or isinstance(merchant, bool):
        raise HTTPException(status_code=422, detail="Webhook merchant identifier is missing")
    value = str(merchant).strip()
    if not value or len(value) > 100:
        raise HTTPException(status_code=422, detail="Webhook merchant identifier is invalid")
    return value


def _lock_merchant(db: Session, merchant_id: str) -> None:
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:merchant_id))"),
        {"merchant_id": merchant_id},
    )


def _store_and_connection(db: Session, merchant_id: str) -> tuple[Store, StoreConnection]:
    store = db.scalar(select(Store).where(Store.salla_store_id == merchant_id).with_for_update())
    if store is None:
        store = Store(
            salla_store_id=merchant_id,
            name=f"Salla Store {merchant_id}",
            currency_code="SAR",
            is_active=True,
        )
        db.add(store)
        db.flush()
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
            external_account_id=merchant_id,
            status="pending",
        )
        db.add(connection)
        db.flush()
    return store, connection


def _safe_event_payload(event_name: str, merchant_id: str, event_data: object) -> dict:
    """Persist only event identifiers and non-sensitive control metadata."""
    safe_data: dict = {}
    if isinstance(event_data, dict):
        for key in ("id", "order_id", "product_id", "customer_id", "sku_id", "scope", "expires", "type"):
            value = event_data.get(key)
            if (isinstance(value, (int, float, bool)) and not isinstance(value, str)) or (
                isinstance(value, str) and len(value) <= 256
            ):
                safe_data[key] = value
        status = event_data.get("status")
        if isinstance(status, dict) and isinstance(status.get("slug"), str):
            safe_data["status"] = status["slug"][:100]
        elif isinstance(status, str):
            safe_data["status"] = status[:100]
    return {"event": event_name, "merchant": merchant_id, "data": safe_data}


def _queue_sync_job(db: Session, store_id: UUID, job_type: str) -> None:
    active_types = ("all", job_type) if job_type != "all" else ("all",)
    active = db.scalar(select(SyncJob).where(
        SyncJob.store_id == store_id,
        SyncJob.job_type.in_(active_types),
        SyncJob.status.in_(("queued", "running")),
    ).with_for_update())
    if active is not None:
        return
    db.add(SyncJob(
        store_id=store_id,
        job_type=job_type,
        status="queued",
        max_attempts=5,
        records_processed=0,
        cursor={},
        scheduled_at=datetime.now(timezone.utc),
    ))


def _event_sync_type(event_name: str) -> str | None:
    if event_name.startswith("order."):
        return "orders"
    if event_name == "product.quantity.low":
        return "inventory"
    if event_name.startswith("product."):
        return "products"
    if event_name.startswith("customer."):
        return "customers"
    return None


def _sync_store_profile(store_id: UUID) -> None:
    """Best-effort profile enrichment after the webhook has been acknowledged."""
    with SessionLocal() as db:
        connection = db.scalar(
            select(StoreConnection).where(
                StoreConnection.store_id == store_id,
                StoreConnection.provider == "salla",
            )
        )
        if connection is None:
            return
        credential = db.scalar(
            select(OAuthCredential).where(OAuthCredential.connection_id == connection.id)
        )
        if credential is None:
            return
        try:
            access_token = decrypt_token(
                credential.encrypted_access_token,
                connection_id=connection.id,
                token_type="access",
                key_version=credential.encryption_key_version,
            )
            response = httpx.get(
                "https://accounts.salla.sa/oauth2/user/info",
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
                timeout=httpx.Timeout(8.0, connect=3.0),
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError, RuntimeError):
            return
        if not isinstance(payload, dict):
            return
        data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        merchant = data.get("merchant") if isinstance(data, dict) else None
        if not isinstance(merchant, dict):
            return
        store = db.get(Store, store_id)
        if store is None:
            return
        name = merchant.get("name")
        domain = merchant.get("domain")
        merchant_id = merchant.get("id")
        if merchant_id is None or str(merchant_id) != store.salla_store_id:
            return
        if isinstance(name, str) and name.strip():
            store.name = name.strip()[:200]
        if isinstance(domain, str) and domain.strip():
            store.domain = domain.strip()[:255].lower()
        db.commit()


@router.post("/salla")
async def receive_salla_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    secret = settings.salla_webhook_secret
    if secret is None:
        raise HTTPException(status_code=503, detail="Salla webhook verification is not configured")

    strategy = request.headers.get("x-salla-security-strategy", "")
    if strategy.lower() != "signature":
        # Never log request bodies, signatures, credentials, or authorization headers.
        logger.warning(
            "Rejected Salla webhook security strategy: strategy=%r",
            strategy[:40],
        )
        raise HTTPException(status_code=401, detail="Unsupported Salla webhook security strategy")

    chunks: list[bytes] = []
    body_size = 0
    async for chunk in request.stream():
        body_size += len(chunk)
        if body_size > MAX_WEBHOOK_BYTES:
            raise HTTPException(status_code=413, detail="Webhook body is too large")
        chunks.append(chunk)
    raw_body = b"".join(chunks)
    if not raw_body:
        raise HTTPException(status_code=400, detail="Webhook body is empty")
    signature = request.headers.get("x-salla-signature", "")
    accepted_secrets = [secret.get_secret_value()]
    if settings.salla_webhook_secret_previous is not None:
        accepted_secrets.append(settings.salla_webhook_secret_previous.get_secret_value())
    signature_matches = [
        verify_salla_signature(raw_body, signature, candidate)
        for candidate in accepted_secrets
    ]
    if not any(signature_matches):
        # Diagnostic metadata only: no secret, signature, body, or token is logged.
        logger.warning(
            "Rejected Salla webhook signature: strategy=%r signature_present=%s "
            "signature_length=%d body_size=%d configured_secret_count=%d",
            strategy[:40],
            bool(signature),
            len(signature),
            len(raw_body),
            len(accepted_secrets),
        )
        raise HTTPException(status_code=401, detail="Invalid Salla webhook signature")

    try:
        payload = json.loads(raw_body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Webhook body must be valid JSON") from None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook payload must be a JSON object")

    event_name = payload.get("event")
    if not isinstance(event_name, str) or not event_name or len(event_name) > 120:
        raise HTTPException(status_code=422, detail="Webhook event name is invalid")
    merchant_id = _merchant_id(payload)
    event_key = hashlib.sha256(raw_body).hexdigest()

    event_data = payload.get("data")
    sanitized = _safe_event_payload(event_name, merchant_id, event_data)

    event = WebhookEvent(
        merchant_id=merchant_id,
        event_name=event_name,
        event_key=event_key,
        payload=sanitized,
        status="received",
    )
    db.add(event)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"received": True, "duplicate": True}

    store = None
    connection = None
    _lock_merchant(db, merchant_id)
    if event_name in {"app.store.authorize", "app.installed"}:
        store, connection = _store_and_connection(db, merchant_id)
    else:
        store = db.scalar(
            select(Store).where(Store.salla_store_id == merchant_id).with_for_update()
        )
        if store is not None:
            connection = db.scalar(
                select(StoreConnection).where(
                    StoreConnection.store_id == store.id,
                    StoreConnection.provider == "salla",
                ).with_for_update()
            )
    if store is not None:
        event.store_id = store.id

    if event_name == "product.deleted" and store is not None and isinstance(event_data, dict):
        deleted_id = event_data.get("id") or event_data.get("product_id")
        if isinstance(deleted_id, (str, int)) and not isinstance(deleted_id, bool):
            product = db.scalar(select(Product).where(
                Product.store_id == store.id,
                Product.salla_product_id == str(deleted_id),
            ).with_for_update())
            if product is not None:
                product.is_active = False
                product.status = "deleted"

    if event_name == "app.installed" and store is not None:
        event.status = "processed"
        event.processed_at = datetime.now(timezone.utc)
        db.add(AuditLog(
            store_id=store.id,
            action="salla.app_installed",
            resource_type="store_connection",
            resource_id=str(connection.id) if connection else None,
            details={"provider": "salla"},
        ))

    if event_name == "app.store.authorize":
        if not isinstance(event_data, dict):
            logger.warning(
                "Rejected Salla authorization event: data_type=%s",
                type(event_data).__name__,
            )
            raise HTTPException(status_code=422, detail="Authorization event data is missing")
        access_token = event_data.get("access_token")
        refresh_token = event_data.get("refresh_token")
        expires = event_data.get("expires")
        scope = event_data.get("scope", "")
        # Log field presence/types only. Never log token values or the webhook body.
        logger.info(
            "Salla authorization payload metadata: keys=%s access_token_present=%s "
            "refresh_token_present=%s expires_type=%s scope_type=%s scope_values=%s",
            sorted(str(key) for key in event_data.keys()),
            isinstance(access_token, str) and bool(access_token),
            isinstance(refresh_token, str) and bool(refresh_token),
            type(expires).__name__,
            type(scope).__name__,
            sorted(scope.split()) if isinstance(scope, str) else (
                sorted(str(item) for item in scope) if isinstance(scope, list) else []
            ),
        )
        if not isinstance(access_token, str) or not access_token:
            logger.warning("Rejected Salla authorization event: access token missing or invalid")
            raise HTTPException(status_code=422, detail="Authorization event omitted access token")
        if not isinstance(refresh_token, str) or not refresh_token:
            logger.warning("Rejected Salla authorization event: refresh token missing or invalid")
            raise HTTPException(status_code=422, detail="Authorization event omitted refresh token")
        if isinstance(scope, str):
            granted_scopes = set(scope.split())
        elif isinstance(scope, list):
            granted_scopes = {str(item) for item in scope}
        else:
            granted_scopes = set()
        required_scopes = {"offline_access", "products.read", "orders.read"}
        effective_scopes = _effective_salla_scopes(granted_scopes)
        missing_scopes = required_scopes - effective_scopes
        if missing_scopes:
            logger.warning("Rejected Salla authorization event: missing required scopes=%s", sorted(missing_scopes))
            raise HTTPException(
                status_code=422,
                detail="Salla authorization is missing required scopes: " + ", ".join(sorted(missing_scopes)),
            )
        if not isinstance(expires, (int, float)) or isinstance(expires, bool) or expires <= 0:
            logger.warning("Rejected Salla authorization event: expiry missing or invalid (type=%s)", type(expires).__name__)
            raise HTTPException(status_code=422, detail="Authorization event expiry is invalid")
        expires_at = datetime.fromtimestamp(expires, tz=timezone.utc)
        connection.granted_scopes = sorted(granted_scopes)
        save_salla_tokens(
            db,
            connection_id=connection.id,
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=expires_at,
            external_account_id=merchant_id,
        )
        event.status = "processed"
        event.processed_at = datetime.now(timezone.utc)
        db.add(AuditLog(
            store_id=store.id,
            action="salla.app_authorized",
            resource_type="store_connection",
            resource_id=str(connection.id),
            details={"provider": "salla", "scope": str(scope)},
        ))
        _queue_sync_job(db, store.id, "all")
        background_tasks.add_task(_sync_store_profile, store.id)

    elif event_name == "app.uninstalled":
        if store is not None:
            if connection is not None:
                credential = db.scalar(
                    select(OAuthCredential).where(
                        OAuthCredential.connection_id == connection.id
                    )
                )
                if credential is not None:
                    db.delete(credential)
                connection.status = "disconnected"
                db.add(AuditLog(
                    store_id=store.id,
                    action="salla.app_uninstalled",
                    resource_type="store_connection",
                    resource_id=str(connection.id),
                    details={"provider": "salla"},
                ))
            event.status = "processed"
            event.processed_at = datetime.now(timezone.utc)

    elif store is not None and connection is not None and connection.status == "connected":
        sync_type = _event_sync_type(event_name)
        if sync_type is not None:
            _queue_sync_job(db, store.id, sync_type)
            event.status = "processed"
            event.processed_at = datetime.now(timezone.utc)

    db.commit()
    return {"received": True, "event": event_name}



@router.get("/events")
def list_webhook_events(
    event_name: str | None = Query(default=None, max_length=120),
    event_status: str | None = Query(default=None, alias="status", max_length=30),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    require_permission(db, user=user, permission_key="team.manage")
    statement = select(WebhookEvent)
    if event_name:
        statement = statement.where(WebhookEvent.event_name == event_name)
    if event_status:
        statement = statement.where(WebhookEvent.status == event_status)
    rows = db.scalars(statement.order_by(
        WebhookEvent.received_at.desc(), WebhookEvent.id.desc()
    ).offset(offset).limit(limit)).all()
    return {
        "items": [{
            "id": str(row.id),
            "store_id": str(row.store_id) if row.store_id else None,
            "merchant_id": row.merchant_id,
            "event_name": row.event_name,
            "status": row.status,
            "error_message": row.error_message,
            "received_at": row.received_at.isoformat(),
            "processed_at": row.processed_at.isoformat() if row.processed_at else None,
            "payload": row.payload,
        } for row in rows],
        "limit": limit,
        "offset": offset,
    }
