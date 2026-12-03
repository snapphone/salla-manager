"""Reusable backend authorization checks for RBAC and store isolation."""
import uuid

from fastapi import HTTPException, status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import Permission, RolePermission, UserRole, UserStoreAccess
from app.models.user import User


def require_store_access(
    db: Session,
    *,
    user: User,
    store_id: uuid.UUID,
) -> None:
    """Raise 404 when a non-admin user cannot access the requested store.

    Returning 404 rather than 403 avoids disclosing the existence of stores
    outside the caller's assignment.
    """
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")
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
) -> None:
    require_store_access(db, user=user, store_id=store_id)
    require_permission(db, user=user, permission_key=permission_key)
