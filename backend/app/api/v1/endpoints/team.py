"""Staff and access management endpoints protected by team RBAC permissions.

No staff deletion endpoint is provided: deactivation preserves historical
references and audit records. Store access is always explicitly assigned.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import AuditLog, Permission, RefreshSession, Role, RolePermission, Store, User, UserRole, UserStoreAccess
from app.schemas.staff import (
    PermissionOut,
    RoleCreate,
    RoleUpdate,
    RoleAssignment,
    RoleOut,
    RolePermissionsUpdate,
    StaffCreate,
    StaffOut,
    StaffPasswordReset,
    StaffUpdate,
    StoreAssignment,
)
from app.services.passwords import hash_password
from app.services.authorization import has_permission, require_permission, require_store_access

router = APIRouter(prefix="/team", tags=["staff management"])


def _require_team_read(db: Session, actor: User) -> None:
    require_permission(db, user=actor, permission_key="team.read")


def _require_team_manage(db: Session, actor: User) -> None:
    require_permission(db, user=actor, permission_key="team.manage")


def _audit(
    db: Session,
    *,
    actor: User,
    request: Request,
    action: str,
    resource_type: str,
    resource_id: UUID,
    details: dict,
) -> None:
    db.add(AuditLog(
        actor_user_id=actor.id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details=details,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:1000] or None,
    ))


@router.get("", response_model=list[StaffOut])
def list_staff(
    store_id: UUID | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[User]:
    _require_team_read(db, actor)
    statement = select(User)
    if not has_permission(db, user=actor, permission_key="team.manage"):
        if store_id is None:
            raise HTTPException(status_code=422, detail="store_id is required for store-scoped team access")
        require_store_access(db, user=actor, store_id=store_id)
        statement = statement.join(
            UserStoreAccess, UserStoreAccess.user_id == User.id
        ).where(UserStoreAccess.store_id == store_id)
    elif store_id is not None:
        statement = statement.join(
            UserStoreAccess, UserStoreAccess.user_id == User.id
        ).where(UserStoreAccess.store_id == store_id)
    return list(db.scalars(statement.order_by(User.email)).unique().all())


@router.post("", response_model=StaffOut, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    _require_team_manage(db, actor)
    email = str(payload.email).strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="Email is already registered")
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=payload.is_active,
        is_platform_admin=False,
    )
    db.add(user)
    try:
        db.flush()
        _audit(db, actor=actor, request=request, action="team.user_created",
               resource_type="user", resource_id=user.id,
               details={"email": email, "is_active": user.is_active})
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from None


@router.patch("/{user_id}", response_model=StaffOut)
def update_staff(
    user_id: UUID,
    payload: StaffUpdate,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    _require_team_manage(db, actor)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Staff member not found")
    changes = payload.model_dump(exclude_unset=True)
    if user.id == actor.id and changes.get("is_active") is False:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account")
    for key, value in changes.items():
        if value is not None:
            setattr(user, key, value.strip() if key == "full_name" else value)
    if changes.get("is_active") is False:
        from datetime import datetime, timezone
        db.query(RefreshSession).filter(
            RefreshSession.user_id == user.id,
            RefreshSession.revoked_at.is_(None),
        ).update({RefreshSession.revoked_at: datetime.now(timezone.utc)}, synchronize_session=False)
    _audit(db, actor=actor, request=request, action="team.user_updated",
           resource_type="user", resource_id=user.id,
           details={"changed_fields": sorted(changes)})
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
def reset_staff_password(
    user_id: UUID,
    payload: StaffPasswordReset,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    _require_team_manage(db, actor)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Staff member not found")
    from datetime import datetime, timezone
    user.password_hash = hash_password(payload.password)
    db.query(RefreshSession).filter(
        RefreshSession.user_id == user.id,
        RefreshSession.revoked_at.is_(None),
    ).update({RefreshSession.revoked_at: datetime.now(timezone.utc)}, synchronize_session=False)
    _audit(db, actor=actor, request=request, action="team.password_reset",
           resource_type="user", resource_id=user.id, details={})
    db.commit()


@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Role]:
    _require_team_read(db, actor)
    return list(db.scalars(select(Role).order_by(Role.name)).all())


@router.put("/{user_id}/roles", status_code=status.HTTP_204_NO_CONTENT)
def assign_role(
    user_id: UUID,
    payload: RoleAssignment,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    _require_team_manage(db, actor)
    user, role = db.get(User, user_id), db.get(Role, payload.role_id)
    if user is None or role is None:
        raise HTTPException(status_code=404, detail="Staff member or role not found")
    if db.get(UserRole, (user.id, role.id)) is None:
        db.add(UserRole(user_id=user.id, role_id=role.id))
        _audit(db, actor=actor, request=request, action="team.role_assigned",
               resource_type="user", resource_id=user.id,
               details={"role_id": str(role.id), "role_name": role.name})
        db.commit()


@router.delete("/{user_id}/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_role(
    user_id: UUID,
    role_id: UUID,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    _require_team_manage(db, actor)
    assignment = db.get(UserRole, (user_id, role_id))
    if assignment is None:
        raise HTTPException(status_code=404, detail="Role assignment not found")
    db.delete(assignment)
    _audit(db, actor=actor, request=request, action="team.role_revoked",
           resource_type="user", resource_id=user_id,
           details={"role_id": str(role_id)})
    db.commit()


@router.put("/{user_id}/stores", status_code=status.HTTP_204_NO_CONTENT)
def assign_store(
    user_id: UUID,
    payload: StoreAssignment,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    _require_team_manage(db, actor)
    user, store = db.get(User, user_id), db.get(Store, payload.store_id)
    if user is None or store is None:
        raise HTTPException(status_code=404, detail="Staff member or store not found")
    if db.get(UserStoreAccess, (user.id, store.id)) is None:
        db.add(UserStoreAccess(user_id=user.id, store_id=store.id))
        _audit(db, actor=actor, request=request, action="team.store_access_granted",
               resource_type="user", resource_id=user.id,
               details={"store_id": str(store.id)})
        db.commit()


@router.delete("/{user_id}/stores/{store_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_store(
    user_id: UUID,
    store_id: UUID,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    _require_team_manage(db, actor)
    assignment = db.get(UserStoreAccess, (user_id, store_id))
    if assignment is None:
        raise HTTPException(status_code=404, detail="Store assignment not found")
    db.delete(assignment)
    _audit(db, actor=actor, request=request, action="team.store_access_revoked",
           resource_type="user", resource_id=user_id,
           details={"store_id": str(store_id)})
    db.commit()



@router.get("/{user_id}/access")
def get_staff_access(
    user_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _require_team_manage(db, actor)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Staff member not found")
    roles = db.scalars(
        select(Role).join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id).order_by(Role.name)
    ).all()
    stores = db.scalars(
        select(Store).join(UserStoreAccess, UserStoreAccess.store_id == Store.id)
        .where(UserStoreAccess.user_id == user_id).order_by(Store.name)
    ).all()
    return {
        "user_id": str(user.id),
        "roles": [{"id": str(role.id), "name": role.name} for role in roles],
        "stores": [{"id": str(store.id), "name": store.name} for store in stores],
    }



@router.get("/roles/{role_id}/permissions")
def get_role_permissions(
    role_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _require_team_read(db, actor)
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Role not found")
    permissions = db.scalars(
        select(Permission).join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id).order_by(Permission.key)
    ).all()
    return {
        "role_id": str(role.id),
        "role_name": role.name,
        "permissions": [{"id": str(item.id), "key": item.key, "description": item.description}
                        for item in permissions],
    }


@router.put("/roles/{role_id}/permissions")
def replace_role_permissions(
    role_id: UUID,
    payload: RolePermissionsUpdate,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _require_team_manage(db, actor)
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Role not found")
    permission_ids = set(payload.permission_ids)
    permissions = list(db.scalars(
        select(Permission).where(Permission.id.in_(permission_ids))
    ).all()) if permission_ids else []
    if len(permissions) != len(permission_ids):
        raise HTTPException(status_code=422, detail="One or more permissions do not exist")
    db.query(RolePermission).filter(RolePermission.role_id == role_id).delete(
        synchronize_session=False
    )
    for permission in permissions:
        db.add(RolePermission(role_id=role_id, permission_id=permission.id))
    _audit(db, actor=actor, request=request, action="team.role_permissions_replaced",
           resource_type="role", resource_id=role_id,
           details={"permission_ids": sorted(str(item) for item in permission_ids)})
    db.commit()
    return {"role_id": str(role_id), "permission_count": len(permissions)}



@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Permission]:
    _require_team_read(db, actor)
    return list(db.scalars(select(Permission).order_by(Permission.key)).all())


@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED)
def create_custom_role(
    payload: RoleCreate,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Role:
    _require_team_manage(db, actor)
    role = Role(
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        is_system=False,
    )
    db.add(role)
    try:
        db.flush()
        _audit(db, actor=actor, request=request, action="team.role_created",
               resource_type="role", resource_id=role.id,
               details={"name": role.name})
        db.commit()
        db.refresh(role)
        return role
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Role name already exists") from None


@router.patch("/roles/{role_id}", response_model=RoleOut)
def update_custom_role(
    role_id: UUID,
    payload: RoleUpdate,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Role:
    _require_team_manage(db, actor)
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.is_system and payload.name is not None and payload.name != role.name:
        raise HTTPException(status_code=400, detail="Built-in role names cannot be changed")
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        if value is not None:
            setattr(role, key, value.strip() if isinstance(value, str) else value)
    _audit(db, actor=actor, request=request, action="team.role_updated",
           resource_type="role", resource_id=role.id,
           details={"changed_fields": sorted(changes)})
    try:
        db.commit()
        db.refresh(role)
        return role
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Role name already exists") from None
