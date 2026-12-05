"""Store-scoped inventory read APIs not covered by the dedicated inventory router."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import Inventory, InventoryMovement, Product, ProductVariant, User
from app.services.authorization import require_store_permission

router = APIRouter(prefix="/stores/{store_id}", tags=["store operations"])


@router.get("/inventory")
def list_inventory(
    store_id: UUID,
    search: str | None = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List inventory with product and variant details for one authorized store."""
    require_store_permission(
        db, user=user, store_id=store_id, permission_key="inventory.read"
    )
    statement = (
        select(Inventory, ProductVariant, Product)
        .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
        .join(Product, Product.id == ProductVariant.product_id)
        .where(
            Inventory.store_id == store_id,
            ProductVariant.store_id == store_id,
            Product.store_id == store_id,
        )
    )
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(
            or_(Product.name.ilike(term), ProductVariant.sku.ilike(term))
        )
    rows = db.execute(
        statement.order_by(Product.name, ProductVariant.sku)
        .offset(offset)
        .limit(limit)
    ).all()
    return {
        "items": [
            {
                "variant_id": str(variant.id),
                "product_id": str(product.id),
                "product_name": product.name,
                "sku": variant.sku,
                "quantity": inventory.quantity,
                "reserved_quantity": inventory.reserved_quantity,
                "is_unlimited": inventory.is_unlimited,
                "available_quantity": (
                    None
                    if inventory.is_unlimited
                    else inventory.quantity - inventory.reserved_quantity
                ),
                "updated_at": inventory.updated_at.isoformat(),
            }
            for inventory, variant, product in rows
        ],
        "limit": limit,
        "offset": offset,
    }


@router.get("/inventory/movements")
def list_inventory_movements(
    store_id: UUID,
    variant_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List stock movements for one store, optionally filtered by variant."""
    require_store_permission(
        db, user=user, store_id=store_id, permission_key="inventory.read"
    )
    statement = select(InventoryMovement).where(
        InventoryMovement.store_id == store_id
    )
    if variant_id:
        statement = statement.where(InventoryMovement.variant_id == variant_id)
    rows = db.scalars(
        statement.order_by(
            InventoryMovement.created_at.desc(), InventoryMovement.id.desc()
        )
        .offset(offset)
        .limit(limit)
    ).all()
    return {
        "items": [
            {
                "id": str(row.id),
                "variant_id": str(row.variant_id),
                "quantity_delta": row.quantity_delta,
                "reason": row.reason,
                "reference_type": row.reference_type,
                "reference_id": row.reference_id,
                "note": row.note,
                "actor_user_id": (
                    str(row.actor_user_id) if row.actor_user_id else None
                ),
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ],
        "limit": limit,
        "offset": offset,
    }
