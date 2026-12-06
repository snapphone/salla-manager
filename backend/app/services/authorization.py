"""Reusable backend authorization checks for RBAC and store isolation."""
import uuid

from fastapi import HTTPException, status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import Permission, RolePermission, Store, UserRole, UserStoreAccess
from app.models.user import User


def require_store_access(
    db: Session,
    *,
    user: User,
    store_id: uuid.UUID,
    allow_inactive: bool = False,
) -> None:
    """Require store existence and either platform-admin or explicit assignment.

    Inactive stores are hidden by default. Lifecycle-management endpoints may
    opt in so an assigned manager can reactivate a store without weakening
    access checks for normal store operations.

    Returning 404 for missing/inactive/unassigned stores avoids disclosing
    stores outside the caller's assignment. This check is centralized so
    every endpoint using this helper gets identical lifecycle enforcement.
    """
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")

    api_key_store_ids = getattr(user, "_api_key_store_ids", None)
    if api_key_store_ids is not None and str(store_id) not in api_key_store_ids:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    store_is_active = db.scalar(
        select(Store.is_active).where(Store.id == store_id)
    )
    if store_is_active is None or (store_is_active is not True and not allow_inactive):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    if user.is_platform_admin:
        return

    allowed = db.scalar(
        select(
            exists().where(
                UserStoreAccess.user_id == user.id,
                UserStoreAccess.store_id == store_id,
            )
        )
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")


def has_permission(db: Session, *, user: User, permission_key: str) -> bool:
    """Check a permission inherited through any role assigned to the user."""
    if not user.is_active:
        return False
    api_key_scopes = getattr(user, "_api_key_scopes", None)
    if api_key_scopes is not None:
        return permission_key in api_key_scopes
    if user.is_platform_admin:
        return True

    statement = (
        select(
            exists()
            .where(UserRole.user_id == user.id)
            .where(RolePermission.role_id == UserRole.role_id)
            .where(RolePermission.permission_id == Permission.id)
            .where(Permission.key == permission_key)
        )
    )
    return bool(db.scalar(statement))


def require_permission(db: Session, *, user: User, permission_key: str) -> None:
    if not has_permission(db, user=user, permission_key=permission_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )


def require_store_permission(
    db: Session,
    *,
    user: User,
    store_id: uuid.UUID,
    permission_key: str,
    allow_inactive: bool = False,
) -> None:
    require_store_access(
        db, user=user, store_id=store_id, allow_inactive=allow_inactive
    )
    require_permission(db, user=user, permission_key=permission_key)
