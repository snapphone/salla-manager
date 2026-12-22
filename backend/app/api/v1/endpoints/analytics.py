"""Store-scoped analytics calculated only from persisted Salla records."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import Customer, Inventory, Order, Product, Store, User, UserStoreAccess
from app.services.authorization import require_permission, require_store_permission

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _default_store_selection(db: Session, user: User) -> tuple[list[UUID], str]:
    """Resolve default analytics stores without widening a managed API key's scope."""
    api_key_store_ids = getattr(user, "_api_key_store_ids", None)
    store_statement = select(Store.id).where(Store.is_active.is_(True))

    if api_key_store_ids is not None:
        # An empty key scope is deliberately an empty result, including for
        # platform administrators. Never fall back to the owner's wider access.
        scoped_ids: list[UUID] = []
        for value in api_key_store_ids:
            try:
                scoped_ids.append(UUID(str(value)))
            except (TypeError, ValueError, AttributeError):
                continue
        if not scoped_ids:
            return [], "api_key_stores"
        store_statement = store_statement.where(Store.id.in_(scoped_ids))
        return list(db.scalars(store_statement).all()), "api_key_stores"

    if not user.is_platform_admin:
        store_statement = store_statement.join(
            UserStoreAccess, UserStoreAccess.store_id == Store.id
        ).where(UserStoreAccess.user_id == user.id)
    store_ids = list(db.scalars(store_statement).all())
    scope = "assigned_stores" if not user.is_platform_admin else "all_stores"
    return store_ids, scope


@router.get("/summary")
def analytics_summary(
    store_ids: list[UUID] = Query(default=[]),
    from_date: date | None = None,
    to_date: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    require_permission(db, user=user, permission_key="analytics.read")
    end_date = to_date or datetime.now(timezone.utc).date()
    start_date = from_date or (end_date - timedelta(days=29))
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="from_date must be on or before to_date")

    if store_ids:
        if len(store_ids) > 50 or len(set(store_ids)) != len(store_ids):
            raise HTTPException(status_code=422, detail="Select up to 50 unique stores")
        for selected_store_id in store_ids:
            require_store_permission(
                db,
                user=user,
                store_id=selected_store_id,
                permission_key="analytics.read",
            )
            store = db.get(Store, selected_store_id)
            if store is None or not store.is_active:
                raise HTTPException(status_code=404, detail="Store not found")
        scope = "store" if len(store_ids) == 1 else "selected_stores"
    else:
        store_ids, scope = _default_store_selection(db, user)

    start_at = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end_at = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)

    if not store_ids:
        return {
            "scope": scope,
            "store_count": 0,
            "period": {"from": start_date.isoformat(), "to": end_date.isoformat()},
            "summary": {
                "orders_count": 0,
                "customers_count": 0,
                "active_products_count": 0,
                "available_stock_units": 0,
                "unlimited_variants_count": 0,
            },
            "order_totals_by_currency": [],
            "orders_by_status": [],
        }

    order_filter = (
        Order.store_id.in_(store_ids),
        Order.placed_at >= start_at,
        Order.placed_at < end_at,
    )
    revenue_rows = db.execute(
        select(
            Order.currency_code,
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_amount), Decimal("0")),
        ).where(*order_filter).group_by(Order.currency_code).order_by(Order.currency_code)
    ).all()
    status_rows = db.execute(
        select(Order.status, func.count(Order.id))
        .where(*order_filter)
        .group_by(Order.status)
        .order_by(func.count(Order.id).desc(), Order.status)
    ).all()
    orders_count = sum(int(row[1]) for row in revenue_rows)

    customers_count = db.scalar(
        select(func.count(Customer.id)).where(Customer.store_id.in_(store_ids))
    ) or 0
    active_products_count = db.scalar(
        select(func.count(Product.id)).where(
            Product.store_id.in_(store_ids), Product.is_active.is_(True)
        )
    ) or 0
    inventory_summary = db.execute(
        select(
            func.coalesce(func.sum(case(
                (Inventory.is_unlimited.is_(False), Inventory.quantity - Inventory.reserved_quantity),
                else_=0,
            )), 0),
            func.count(case((Inventory.is_unlimited.is_(True), Inventory.id))),
        ).where(Inventory.store_id.in_(store_ids))
    ).one()

    return {
        "scope": scope,
        "store_count": len(store_ids),
        "period": {"from": start_date.isoformat(), "to": end_date.isoformat()},
        "summary": {
            "orders_count": orders_count,
            "customers_count": int(customers_count),
            "active_products_count": int(active_products_count),
            "available_stock_units": int(inventory_summary[0] or 0),
            "unlimited_variants_count": int(inventory_summary[1] or 0),
        },
        "order_totals_by_currency": [{
            "currency_code": row[0],
            "orders_count": int(row[1]),
            "total_amount": str(row[2]),
        } for row in revenue_rows],
        "orders_by_status": [{
            "status": row[0],
            "orders_count": int(row[1]),
        } for row in status_rows],
    }
