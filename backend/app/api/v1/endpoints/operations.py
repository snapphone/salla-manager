"""Read-only operational data APIs; every query is scoped to an authorized store."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import (
    Customer, Inventory, InventoryMovement, Order, OrderItem,
    Product, ProductVariant, Store, User,
)
from app.services.authorization import require_store_permission

router = APIRouter(prefix="/stores/{store_id}", tags=["store operations"])


def _authorize(db: Session, user: User, store_id: UUID, permission: str) -> None:
    require_store_permission(db, user=user, store_id=store_id, permission_key=permission)
    if db.get(Store, store_id) is None:
        raise HTTPException(status_code=404, detail="Store not found")


@router.get("/products")
def list_products(
    store_id: UUID,
    search: str | None = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _authorize(db, user, store_id, "products.read")
    statement = select(Product).where(Product.store_id == store_id)
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(or_(Product.name.ilike(term), Product.salla_product_id.ilike(term)))
    statement = statement.order_by(Product.name, Product.id).offset(offset).limit(limit)
    rows = db.scalars(statement.options(selectinload(Product.variants))).all()
    return {
        "items": [{
            "id": str(row.id), "salla_product_id": row.salla_product_id,
            "name": row.name, "description": row.description,
            "product_type": row.product_type, "status": row.status,
            "is_active": row.is_active,
            "variants": [{
                "id": str(v.id), "salla_variant_id": v.salla_variant_id,
                "sku": v.sku, "barcode": v.barcode, "name": v.name,
                "price": str(v.price) if v.price is not None else None,
                "options": v.options,
            } for v in row.variants],
        } for row in rows],
        "limit": limit, "offset": offset,
    }


@router.get("/inventory")
def list_inventory(
    store_id: UUID,
    search: str | None = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _authorize(db, user, store_id, "inventory.read")
    statement = (
        select(Inventory, ProductVariant, Product)
        .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
        .join(Product, Product.id == ProductVariant.product_id)
        .where(Inventory.store_id == store_id, ProductVariant.store_id == store_id,
               Product.store_id == store_id)
    )
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(or_(Product.name.ilike(term), ProductVariant.sku.ilike(term)))
    rows = db.execute(statement.order_by(Product.name, ProductVariant.sku)
                      .offset(offset).limit(limit)).all()
    return {
        "items": [{
            "variant_id": str(variant.id), "product_id": str(product.id),
            "product_name": product.name, "sku": variant.sku,
            "quantity": inventory.quantity,
            "reserved_quantity": inventory.reserved_quantity,
            "is_unlimited": inventory.is_unlimited,
            "available_quantity": None if inventory.is_unlimited else inventory.quantity - inventory.reserved_quantity,
            "updated_at": inventory.updated_at.isoformat(),
        } for inventory, variant, product in rows],
        "limit": limit, "offset": offset,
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
    _authorize(db, user, store_id, "inventory.read")
    statement = select(InventoryMovement).where(InventoryMovement.store_id == store_id)
    if variant_id:
        statement = statement.where(InventoryMovement.variant_id == variant_id)
    rows = db.scalars(statement.order_by(
        InventoryMovement.created_at.desc(), InventoryMovement.id.desc()
    ).offset(offset).limit(limit)).all()
    return {"items": [{
        "id": str(row.id), "variant_id": str(row.variant_id),
        "quantity_delta": row.quantity_delta, "reason": row.reason,
        "reference_type": row.reference_type, "reference_id": row.reference_id,
        "note": row.note, "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
        "created_at": row.created_at.isoformat(),
    } for row in rows], "limit": limit, "offset": offset}


@router.get("/orders")
def list_orders(
    store_id: UUID,
    status_filter: str | None = Query(default=None, alias="status", max_length=80),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _authorize(db, user, store_id, "orders.read")
    statement = select(Order).where(Order.store_id == store_id)
    if status_filter:
        statement = statement.where(Order.status == status_filter)
    rows = db.scalars(statement.order_by(
        Order.placed_at.desc().nullslast(), Order.id.desc()
    ).offset(offset).limit(limit)).all()
    return {"items": [{
        "id": str(row.id), "salla_order_id": row.salla_order_id,
        "customer_id": str(row.customer_id) if row.customer_id else None,
        "status": row.status, "currency_code": row.currency_code,
        "total_amount": str(row.total_amount),
        "placed_at": row.placed_at.isoformat() if row.placed_at else None,
    } for row in rows], "limit": limit, "offset": offset}


@router.get("/orders/{order_id}")
def get_order(
    store_id: UUID,
    order_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _authorize(db, user, store_id, "orders.read")
    order = db.scalar(
        select(Order).where(Order.id == order_id, Order.store_id == store_id)
        .options(selectinload(Order.items))
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return {
        "id": str(order.id), "salla_order_id": order.salla_order_id,
        "customer_id": str(order.customer_id) if order.customer_id else None,
        "status": order.status, "currency_code": order.currency_code,
        "total_amount": str(order.total_amount),
        "placed_at": order.placed_at.isoformat() if order.placed_at else None,
        "items_preview": order.metadata_json.get("items_preview", []),
        "items": [{
            "id": str(item.id), "product_variant_id": str(item.product_variant_id) if item.product_variant_id else None,
            "salla_item_id": item.salla_item_id, "product_name": item.product_name,
            "sku": item.sku, "quantity": item.quantity,
            "unit_price": str(item.unit_price), "total_price": str(item.total_price),
        } for item in order.items],
    }


@router.get("/customers")
def list_customers(
    store_id: UUID,
    search: str | None = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _authorize(db, user, store_id, "customers.read")
    statement = select(Customer).where(Customer.store_id == store_id)
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(or_(Customer.name.ilike(term), Customer.email.ilike(term),
                                        Customer.mobile.ilike(term), Customer.salla_customer_id.ilike(term)))
    rows = db.scalars(statement.order_by(Customer.name, Customer.id)
                      .offset(offset).limit(limit)).all()
    return {"items": [{
        "id": str(row.id), "salla_customer_id": row.salla_customer_id,
        "name": row.name, "email": row.email, "mobile": row.mobile,
    } for row in rows], "limit": limit, "offset": offset}
