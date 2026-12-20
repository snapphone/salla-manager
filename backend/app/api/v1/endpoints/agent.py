"""Service-authenticated, store-scoped read endpoints for AI agents."""
import secrets
import unicodedata
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models import Customer, Order, Product, ProductVariant, Store
from app.api.v1.endpoints.products import _base_statement, _product_payload
from app.models.api_key import APIKey
from app.services.api_keys import authenticate_api_key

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



def verify_customer_agent_api_key(
    x_api_key: str = Header(..., alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> APIKey:
    """Authenticate a managed key for customer lookup agents."""
    return authenticate_api_key(db, x_api_key)


def _normalize_saudi_mobile(phone: str) -> str:
    """Normalize common Saudi mobile formats to the canonical 9665XXXXXXXX form.

    Accepts local 05XXXXXXXX / 5XXXXXXXX numbers and international
    +9665XXXXXXXX / 009665XXXXXXXX numbers. Also tolerates a duplicated
    national trunk zero after the country code (96605... / 0096605...),
    whitespace and punctuation, and Arabic-Indic decimal digits.
    """
    digits = "".join(
        str(unicodedata.digit(character))
        for character in phone
        if character.isdecimal()
    )

    if digits.startswith("00966"):
        digits = digits[5:]
    elif digits.startswith("966"):
        digits = digits[3:]

    # The national trunk prefix 0 is not used after the country code.
    if digits.startswith("05"):
        digits = digits[1:]

    if len(digits) != 9 or not digits.startswith("5"):
        raise HTTPException(
            status_code=422,
            detail="Phone must be a valid Saudi mobile number (05XXXXXXXX or +9665XXXXXXXX)",
        )

    return "966" + digits


@router.get("/customers/by-phone")
def get_customer_by_phone(
    store_id: UUID = Query(..., description="Internal Salla Manager store UUID"),
    phone: str = Query(..., min_length=9, max_length=30),
    api_key: APIKey = Depends(verify_customer_agent_api_key),
    db: Session = Depends(get_db),
) -> dict:
    """Find one customer by Saudi mobile number in one explicitly authorized store."""
    if "customers.read" not in (api_key.scopes or []):
        raise HTTPException(status_code=403, detail="API key lacks customers.read scope")
    if str(store_id) not in (api_key.store_ids or []):
        raise HTTPException(status_code=403, detail="API key is not authorized for this store")

    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    normalized_phone = _normalize_saudi_mobile(phone)
    stored_digits = func.regexp_replace(Customer.mobile, "[^0-9]", "", "g")
    stored_phone = case(
        (stored_digits.like("00966%"), func.substring(stored_digits, 3)),
        (stored_digits.like("966%"), stored_digits),
        (stored_digits.like("05%"), func.concat("966", func.substring(stored_digits, 2))),
        (stored_digits.like("5%"), func.concat("966", stored_digits)),
        else_=stored_digits,
    )
    matches = db.scalars(
        select(Customer).where(
            Customer.store_id == store_id,
            stored_phone == normalized_phone,
        ).order_by(Customer.id.asc()).limit(2)
    ).all()
    if len(matches) > 1:
        raise HTTPException(
            status_code=409,
            detail="Multiple customers in this store share the phone number; lookup is ambiguous",
        )
    customer = matches[0] if matches else None
    if customer is None:
        return {
            "success": True,
            "found": False,
            "store_id": str(store_id),
            "phone": normalized_phone,
            "customer": None,
        }

    order_filters = [
        Order.store_id == store_id,
        Order.customer_id == customer.id,
    ]
    order_count, total_amount = db.execute(
        select(
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_amount), 0),
        ).where(*order_filters)
    ).one()
    last_order = db.scalar(
        select(Order).where(*order_filters)
        .order_by(Order.placed_at.desc().nullslast(), Order.created_at.desc(), Order.id.desc())
        .limit(1)
    )

    return {
        "success": True,
        "found": True,
        "store_id": str(store_id),
        "customer": {
            "id": str(customer.id),
            "salla_customer_id": customer.salla_customer_id,
            "name": customer.name,
            "mobile": customer.mobile,
            "email": customer.email,
            "created_at": customer.created_at.isoformat() if customer.created_at else None,
        },
        "orders": {
            "count": int(order_count or 0),
            "total_amount": str(total_amount),
            "currency_code": store.currency_code,
            "last_order": {
                "id": str(last_order.id),
                "salla_order_id": last_order.salla_order_id,
                "status": last_order.status,
                "total_amount": str(last_order.total_amount),
                "currency_code": last_order.currency_code,
                "placed_at": last_order.placed_at.isoformat() if last_order.placed_at else None,
            } if last_order else None,
        },
    }
