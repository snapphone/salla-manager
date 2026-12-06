"""Service-authenticated, store-scoped read endpoints for AI agents."""
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import and_, func, or_, select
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


def _escape_like(value: str) -> str:
    """Treat user-provided LIKE metacharacters as literal search characters."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _product_search_filter(query: str):
    """Match every query word across product and variant searchable fields."""
    searchable_fields = (
        Product.name,
        Product.description,
        Product.salla_product_id,
    )
    def variant_match(pattern: str):
        return Product.variants.any(
            or_(
                ProductVariant.sku.ilike(pattern, escape="\\"),
                ProductVariant.barcode.ilike(pattern, escape="\\"),
                ProductVariant.name.ilike(pattern, escape="\\"),
            )
        )

    # AND between words, OR between searchable fields. This supports natural
    # multi-word queries without requiring the exact phrase to be contiguous.
    word_filters = []
    for word in query.split():
        pattern = f"%{_escape_like(word)}%"
        word_filters.append(
            or_(
                *(field.ilike(pattern, escape="\\") for field in searchable_fields),
                variant_match(pattern),
            )
        )
    return and_(*word_filters)


@router.get("/products")
def list_agent_products(
    store_id: UUID = Query(..., description="Internal Salla Manager store UUID"),
    q: str | None = Query(default=None, max_length=200),
    status_filter: str | None = Query(default=None, alias="status", min_length=1, max_length=50),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    authenticated: bool = Depends(verify_agent_api_key),
    db: Session = Depends(get_db),
) -> dict:
    """Return a paginated product catalog for exactly one active store.

    Search supports product name, description, Salla product ID, variant name,
    SKU and barcode. A store UUID is mandatory; no all-stores query is allowed.
    """
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    normalized_query = " ".join(q.split()) if q and q.strip() else None
    filters = [
        Product.store_id == store_id,
        Product.is_active.is_(True),
    ]

    if normalized_query:
        filters.append(_product_search_filter(normalized_query))
    if status_filter:
        filters.append(Product.status == status_filter.strip())

    total = db.scalar(
        select(func.count(Product.id)).where(*filters)
    ) or 0
    products = db.scalars(
        _base_statement(store_id)
        .where(*filters)
        .order_by(Product.name.asc(), Product.id.asc())
        .offset(offset)
        .limit(limit)
    ).unique().all()

    return {
        "success": True,
        "items": [_product_payload(product) for product in products],
        "pagination": {
            "limit": limit,
            "offset": offset,
            "total": int(total),
            "has_more": offset + len(products) < total,
        },
    }
