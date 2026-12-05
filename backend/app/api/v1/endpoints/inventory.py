"""Audited manual inventory adjustments with store isolation and row locking."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import AuditLog, Inventory, InventoryMovement, Store, User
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
