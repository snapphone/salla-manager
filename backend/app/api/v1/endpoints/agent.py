"""Service-authenticated, store-scoped read endpoints for AI agents."""
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models import Product, ProductVariant, Store
from app.api.v1.endpoints.products import _base_statement, _product_payload

router = APIRouter(prefix="/agent", tags=["AI agent"])


def verify_agent_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> bool:
    """Authenticate trusted service-to-service callers without staff JWTs."""
    expected = settings.api_key.get_secret_value()
    if not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid API key")
    return True


@router.get("/products")
def list_agent_products(
    store_id: UUID = Query(..., description="Internal Salla Manager store UUID"),
    q: str | None = Query(default=None, min_length=1, max_length=200),
    status_filter: str | None = Query(default=None, alias="status", min_length=1, max_length=50),
    # is_active: bool | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    authenticated: bool = Depends(verify_agent_api_key),
    db: Session = Depends(get_db),
) -> dict:
    """Return products for exactly one active store to an authenticated AI agent.

    A store UUID is mandatory; this endpoint never performs an implicit
    all-stores query. Keep API keys server-side (for example, in n8n credentials).
    """
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    filters = [Product.store_id == store_id]
    if q:
        term = f"%{q.strip()}%"
        filters.append(or_(
            Product.name.ilike(term),
            Product.salla_product_id.ilike(term),
            Product.variants.any(ProductVariant.sku.ilike(term)),
            Product.variants.any(ProductVariant.barcode.ilike(term)),
        ))
    if status_filter:
        filters.append(Product.status == status_filter.strip())
    # if is_active is not None:
    filters.append(Product.is_active.is_(True))# only pub products 

    total = db.scalar(select(func.count(Product.id)).where(*filters)) or 0
    products = db.scalars(
        _base_statement(store_id)
        .where(*filters)
        .order_by(Product.name.asc(), Product.id.asc())
        .offset(offset)
        .limit(limit)
    ).unique().all()

    return {
        "success": True,
        # "store": {
        #     "id": str(store.id),
        #     "name": store.name,
        #     "currency_code": store.currency_code,
        # }, dont show store, keep this commented
        "items": [_product_payload(product) for product in products],
        "pagination": {
            "limit": limit,
            "offset": offset,
            "total": int(total),
            "has_more": offset + len(products) < total,
        },
    }
