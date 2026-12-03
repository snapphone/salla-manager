"""Auditable activity feed with per-store visibility enforcement."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import AuditLog, Store, User, UserStoreAccess
from app.services.authorization import require_permission, require_store_access

router = APIRouter(prefix="/audit-logs", tags=["audit logs"])


@router.get("")
def list_audit_logs(
    store_id: UUID | None = None,
    action: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    require_permission(db, user=user, permission_key="audit_logs.read")
    statement = select(AuditLog)
    if store_id is not None:
        require_store_access(db, user=user, store_id=store_id)
        if db.get(Store, store_id) is None:
            raise HTTPException(status_code=404, detail="Store not found")
        statement = statement.where(AuditLog.store_id == store_id)
    elif not user.is_platform_admin:
        statement = statement.join(
            UserStoreAccess, UserStoreAccess.store_id == AuditLog.store_id
        ).where(UserStoreAccess.user_id == user.id)
    if action:
        statement = statement.where(AuditLog.action == action)
    statement = statement.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    rows = db.scalars(statement.offset(offset).limit(limit)).all()
    return {
        "items": [
            {
                "id": str(row.id),
                "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
                "store_id": str(row.store_id) if row.store_id else None,
                "action": row.action,
                "resource_type": row.resource_type,
                "resource_id": row.resource_id,
                "details": row.details,
                "ip_address": row.ip_address,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ],
        "limit": limit,
        "offset": offset,
    }
