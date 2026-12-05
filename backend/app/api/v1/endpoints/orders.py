"""Store-scoped order read APIs."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import Customer, Order, Store, User
from app.services.authorization import require_store_permission

router = APIRouter(prefix="/stores/{store_id}/orders", tags=["orders"])


def _payload(order: Order) -> dict:
    customer = None
    if order.customer_id:
        # Customer is fetched by the store-scoped query in the endpoint.
        customer = getattr(order, "_customer_payload", None)
    return {
        "id": str(order.id),
        "store_id": str(order.store_id),
        "salla_order_id": order.salla_order_id,
        "customer": customer,
        "status": order.status,
        "currency_code": order.currency_code,
        "total_amount": str(order.total_amount),
        "placed_at": order.placed_at.isoformat() if order.placed_at else None,
        "source_updated_at": order.source_updated_at.isoformat() if order.source_updated_at else None,
        "items": [
            {
                "id": str(item.id),
                "salla_item_id": item.salla_item_id,
                "product_variant_id": str(item.product_variant_id) if item.product_variant_id else None,
                "product_name": item.product_name,
                "sku": item.sku,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
                "total_price": str(item.total_price),
            }
            for item in order.items
        ],
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }


def _attach_customer(db: Session, order: Order) -> None:
    if order.customer_id:
        customer = db.scalar(
            select(Customer).where(
                Customer.id == order.customer_id,
                Customer.store_id == order.store_id,
            )
        )
        if customer:
            order._customer_payload = {
                "id": str(customer.id),
                "name": customer.name,
                "email": customer.email,
                "mobile": customer.mobile,
                "salla_customer_id": customer.salla_customer_id,
            }


@router.get("")
def list_orders(
    store_id: UUID,
    q: str | None = Query(default=None, min_length=1, max_length=200),
    status_filter: str | None = Query(default=None, alias="status", min_length=1, max_length=80),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    require_store_permission(db, user=user, store_id=store_id, permission_key="orders.read")
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    filters = [Order.store_id == store_id]
    if status_filter:
        filters.append(Order.status == status_filter.strip())
    if q:
        term = f"%{q.strip()}%"
        customer_match = select(Customer.id).where(
            Customer.id == Order.customer_id,
            Customer.store_id == store_id,
            or_(Customer.name.ilike(term), Customer.email.ilike(term), Customer.mobile.ilike(term)),
        ).exists()
        filters.append(or_(Order.salla_order_id.ilike(term), customer_match))

    total = int(db.scalar(select(func.count(Order.id)).where(*filters)) or 0)
    orders = db.scalars(
        select(Order)
        .where(*filters)
        .options(selectinload(Order.items))
        .order_by(Order.placed_at.desc().nullslast(), Order.created_at.desc(), Order.id.desc())
        .offset(offset)
        .limit(limit)
    ).unique().all()
    for order in orders:
        _attach_customer(db, order)
    items = [_payload(order) for order in orders]
    return {
        "store_id": str(store_id),
        "items": items,
        "pagination": {
            "limit": limit, "offset": offset, "total": total,
            "has_more": offset + len(items) < total,
        },
    }


@router.get("/{order_id}")
def get_order(
    store_id: UUID,
    order_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    require_store_permission(db, user=user, store_id=store_id, permission_key="orders.read")
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.store_id == store_id)
        .options(selectinload(Order.items))
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    _attach_customer(db, order)
    return _payload(order)
