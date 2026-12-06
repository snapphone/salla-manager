"""Idempotent bootstrap for the platform's built-in roles and permissions."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Permission, Role, RolePermission


PERMISSIONS = {
    "stores.read": "View assigned stores",
    "stores.manage": "Create and manage stores",
    "products.read": "View products",
    "products.manage": "Create and update products",
    "inventory.read": "View inventory",
    "inventory.manage": "Manage inventory",
    "orders.read": "View orders",
    "orders.manage": "Manage orders",
    "customers.read": "View customers",
    "analytics.read": "View analytics and reports",
    "marketing.read": "View Salla coupons and special offers",
    "marketing.manage": "Manage Salla coupons and special offers",
    "team.read": "View team members",
    "team.manage": "Manage team members and assignments",
    "settings.manage": "Manage store and platform settings",
    "audit_logs.read": "View activity and audit logs",
}

ROLE_PERMISSIONS = {
    "Admin": set(PERMISSIONS),
    "Store Manager": {
        "stores.read", "products.read", "products.manage",
        "inventory.read", "inventory.manage", "orders.read", "orders.manage",
        "customers.read", "analytics.read", "marketing.read", "marketing.manage", "team.read", "settings.manage",
        "audit_logs.read",
    },
    "Inventory Manager": {
        "stores.read", "products.read", "inventory.read", "inventory.manage",
    },
    "Order Manager": {
        "stores.read", "orders.read", "orders.manage", "customers.read",
    },
    "Viewer": {
        "stores.read", "products.read", "inventory.read", "orders.read",
        "customers.read", "analytics.read", "marketing.read",
    },
}


def seed_default_rbac(db: Session, *, commit: bool = True) -> None:
    """Insert missing built-ins without overwriting administrator customizations.

    Set commit=False when composing the seed operation into a larger transaction.
    """
    permissions: dict[str, Permission] = {}
    for key, description in PERMISSIONS.items():
        permission = db.scalar(select(Permission).where(Permission.key == key))
        if permission is None:
            permission = Permission(key=key, description=description)
            db.add(permission)
            db.flush()
        permissions[key] = permission

    for role_name, permission_keys in ROLE_PERMISSIONS.items():
        role = db.scalar(select(Role).where(Role.name == role_name))
        if role is None:
            role = Role(
                name=role_name,
                description=f"Built-in {role_name} role",
                is_system=True,
            )
            db.add(role)
            db.flush()

        existing_ids = set(
            db.scalars(
                select(RolePermission.permission_id).where(
                    RolePermission.role_id == role.id
                )
            ).all()
        )
        for key in permission_keys:
            permission = permissions[key]
            if permission.id not in existing_ids:
                db.add(RolePermission(role_id=role.id, permission_id=permission.id))

    if commit:
        db.commit()
    else:
        db.flush()
