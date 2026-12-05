"""Store-scoped inventory reads and audited manual stock adjustments."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import (
    AuditLog,
    Inventory,
    InventoryMovement,
    Product,
    ProductVariant,
    Store,
    User,
)
from app.services.authorization import require_store_permission

router = APIRouter(prefix="/stores/{store_id}/inventory", tags=["inventory"])


class InventoryAdjustmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity_delta: int = Field(ge=-1_000_000, le=1_000_000)
    reason: str = Field(min_length=3, max_length=100)
    note: str | None = Field(default=None, max_length=2000)
    reference_type: str | None = Field(default=None, max_length=80)
    reference_id: str | None = Field(default=None, max_length=150)

    @field_validator("quantity_delta")
    @classmethod
    def quantity_delta_must_not_be_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("quantity_delta must not be zero")
        return value


def _inventory_payload(inventory: Inventory, variant: ProductVariant, product: Product) -> dict:
    available = (
        None
        if inventory.is_unlimited
        else inventory.quantity - inventory.reserved_quantity
    )
    return {
        "store_id": str(inventory.store_id),
        "variant_id": str(variant.id),
        "product_id": str(product.id),
        "salla_product_id": product.salla_product_id,
        "salla_variant_id": variant.salla_variant_id,
        "product_name": product.name,
        "variant_name": variant.name,
        "sku": variant.sku,
        "barcode": variant.barcode,
        "quantity": inventory.quantity,
        "reserved_quantity": inventory.reserved_quantity,
        "available_quantity": available,
        "is_unlimited": inventory.is_unlimited,
        "updated_at": inventory.updated_at.isoformat() if inventory.updated_at else None,
    }


@router.get("")
def list_inventory(
    store_id: UUID,
    q: str | None = Query(default=None, min_length=1, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List inventory rows for one authorized store, with optional catalog search."""
    require_store_permission(
        db, user=user, store_id=store_id, permission_key="inventory.read"
    )
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    statement = (
        select(Inventory, ProductVariant, Product)
        .join(
            ProductVariant,
            (ProductVariant.id == Inventory.variant_id)
            & (ProductVariant.store_id == Inventory.store_id),
        )
        .join(
            Product,
            (Product.id == ProductVariant.product_id)
            & (Product.store_id == Inventory.store_id),
        )
        .where(Inventory.store_id == store_id)
    )
    if q:
        term = f"%{q.strip()}%"
        statement = statement.where(or_(
            Product.name.ilike(term),
            Product.salla_product_id.ilike(term),
            ProductVariant.name.ilike(term),
            ProductVariant.sku.ilike(term),
            ProductVariant.barcode.ilike(term),
            ProductVariant.salla_variant_id.ilike(term),
        ))

    count_statement = (
        select(func.count(Inventory.id))
        .select_from(Inventory)
        .join(
            ProductVariant,
            (ProductVariant.id == Inventory.variant_id)
            & (ProductVariant.store_id == Inventory.store_id),
        )
        .join(
            Product,
            (Product.id == ProductVariant.product_id)
            & (Product.store_id == Inventory.store_id),
        )
        .where(Inventory.store_id == store_id)
    )
    if q:
        term = f"%{q.strip()}%"
        count_statement = count_statement.where(or_(
            Product.name.ilike(term),
            Product.salla_product_id.ilike(term),
            ProductVariant.name.ilike(term),
            ProductVariant.sku.ilike(term),
            ProductVariant.barcode.ilike(term),
            ProductVariant.salla_variant_id.ilike(term),
        ))

    total = int(db.scalar(count_statement) or 0)
    rows = db.execute(
        statement
        .order_by(Product.name.asc(), ProductVariant.name.asc(), Inventory.id.asc())
        .offset(offset)
        .limit(limit)
    ).all()

    items = [
        _inventory_payload(inventory, variant, product)
        for inventory, variant, product in rows
    ]
    return {
        "store_id": str(store_id),
        "items": items,
        "pagination": {
            "limit": limit,
            "offset": offset,
            "total": total,
            "has_more": offset + len(items) < total,
        },
    }


@router.get("/{variant_id}/movements")
def list_inventory_movements(
    store_id: UUID,
    variant_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return a variant's stock movement history without crossing store boundaries."""
    require_store_permission(
        db, user=user, store_id=store_id, permission_key="inventory.read"
    )
    variant_exists = db.scalar(
        select(ProductVariant.id).where(
            ProductVariant.id == variant_id,
            ProductVariant.store_id == store_id,
        )
    )
    if variant_exists is None:
        raise HTTPException(status_code=404, detail="Product variant not found")

    filters = [
        InventoryMovement.store_id == store_id,
        InventoryMovement.variant_id == variant_id,
    ]
    total = int(
        db.scalar(
            select(func.count(InventoryMovement.id)).where(*filters)
        ) or 0
    )
    movements = db.scalars(
        select(InventoryMovement)
        .where(*filters)
        .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    items = [
        {
            "id": str(movement.id),
            "store_id": str(movement.store_id),
            "variant_id": str(movement.variant_id),
            "quantity_delta": movement.quantity_delta,
            "reason": movement.reason,
            "reference_type": movement.reference_type,
            "reference_id": movement.reference_id,
            "note": movement.note,
            "actor_user_id": str(movement.actor_user_id) if movement.actor_user_id else None,
            "created_at": movement.created_at.isoformat() if movement.created_at else None,
        }
        for movement in movements
    ]
    return {
        "store_id": str(store_id),
        "variant_id": str(variant_id),
        "items": items,
        "pagination": {
            "limit": limit,
            "offset": offset,
            "total": total,
            "has_more": offset + len(items) < total,
        },
    }


@router.post("/{variant_id}/adjustments", status_code=status.HTTP_201_CREATED)
def adjust_inventory(
    store_id: UUID,
    variant_id: UUID,
    payload: InventoryAdjustmentRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Apply a signed stock delta and persist its movement and audit record atomically."""
    require_store_permission(
        db, user=user, store_id=store_id, permission_key="inventory.manage"
    )
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    inventory = db.scalar(
        select(Inventory)
        .where(
            Inventory.store_id == store_id,
            Inventory.variant_id == variant_id,
        )
        .with_for_update()
    )
    if inventory is None:
        raise HTTPException(
            status_code=404,
            detail="Inventory record not found; synchronize this store first",
        )
    if inventory.is_unlimited:
        raise HTTPException(
            status_code=409,
            detail="Unlimited inventory cannot be manually adjusted",
        )

    previous_quantity = inventory.quantity
    new_quantity = previous_quantity + payload.quantity_delta
    if new_quantity < inventory.reserved_quantity:
        raise HTTPException(
            status_code=409,
            detail="Adjustment would reduce stock below the reserved quantity",
        )

    reason = payload.reason.strip()
    if not reason:
        raise HTTPException(status_code=422, detail="Reason must not be blank")

    inventory.quantity = new_quantity
    movement = InventoryMovement(
        store_id=store_id,
        variant_id=variant_id,
        quantity_delta=payload.quantity_delta,
        reason=reason,
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
        note=payload.note,
        actor_user_id=user.id,
    )
    audit = AuditLog(
        actor_user_id=user.id,
        store_id=store_id,
        action="inventory.adjusted",
        resource_type="inventory",
        resource_id=str(variant_id),
        details={
            "quantity_before": previous_quantity,
            "quantity_delta": payload.quantity_delta,
            "quantity_after": new_quantity,
            "reason": reason,
            "reference_type": payload.reference_type,
            "reference_id": payload.reference_id,
        },
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:1000] or None,
    )
    db.add_all([movement, audit])
    try:
        db.commit()
        db.refresh(inventory)
        db.refresh(movement)
    except Exception:
        db.rollback()
        raise

    return {
        "store_id": str(store_id),
        "variant_id": str(variant_id),
        "quantity_before": previous_quantity,
        "quantity_delta": payload.quantity_delta,
        "quantity_after": inventory.quantity,
        "reserved_quantity": inventory.reserved_quantity,
        "available_quantity": inventory.quantity - inventory.reserved_quantity,
        "movement_id": str(movement.id),
        "updated_at": inventory.updated_at.isoformat(),
    }
