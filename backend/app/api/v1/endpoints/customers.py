"""Store-scoped customer directory read API."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import Customer, Store, User
from app.services.authorization import require_store_permission

router = APIRouter(prefix="/stores/{store_id}/customers", tags=["customers"])


def _payload(customer: Customer) -> dict:
    return {
        "id": str(customer.id),
        "store_id": str(customer.store_id),
        "salla_customer_id": customer.salla_customer_id,
        "name": customer.name,
        "email": customer.email,
        "mobile": customer.mobile,
        "created_at": customer.created_at.isoformat() if customer.created_at else None,
        "updated_at": customer.updated_at.isoformat() if customer.updated_at else None,
    }


@router.get("")
def list_customers(
    store_id: UUID,
    q: str | None = Query(default=None, min_length=1, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    require_store_permission(db, user=user, store_id=store_id, permission_key="customers.read")
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    filters = [Customer.store_id == store_id]
    if q:
        term = f"%{q.strip()}%"
        filters.append(or_(
            Customer.name.ilike(term),
            Customer.email.ilike(term),
            Customer.mobile.ilike(term),
            Customer.salla_customer_id.ilike(term),
        ))
    total = int(db.scalar(select(func.count(Customer.id)).where(*filters)) or 0)
    customers = db.scalars(
        select(Customer).where(*filters)
        .order_by(Customer.name.asc().nullslast(), Customer.id.asc())
        .offset(offset).limit(limit)
    ).all()
    items = [_payload(customer) for customer in customers]
    return {
        "store_id": str(store_id),
        "items": items,
        "pagination": {
            "limit": limit, "offset": offset, "total": total,
            "has_more": offset + len(items) < total,
        },
    }
