"""Service-authenticated, store-scoped read endpoints for AI agents."""
import unicodedata

import phonenumbers
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Customer, Order, Product, ProductVariant, Store
from app.api.v1.endpoints.products import _base_statement, _product_payload
from app.models.api_key import APIKey
from app.services.api_keys import authenticate_api_key

router = APIRouter(prefix="/agent", tags=["AI agent"])


def verify_managed_agent_api_key(
    x_api_key: str = Header(..., alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> APIKey:
    """Authenticate a managed API key for service-to-service agent routes."""
    return authenticate_api_key(db, x_api_key)


def _require_agent_api_key_scope(
    api_key: APIKey,
    *,
    store_id: UUID,
    permission: str,
) -> None:
    """Enforce both endpoint permission and explicit per-store API key scope."""
    if permission not in (api_key.scopes or []):
        raise HTTPException(status_code=403, detail=f"API key lacks {permission} scope")
    if str(store_id) not in (api_key.store_ids or []):
        raise HTTPException(status_code=403, detail="API key is not authorized for this store")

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
    api_key: APIKey = Depends(verify_managed_agent_api_key),
    db: Session = Depends(get_db),
) -> dict:
    """Return a paginated product catalog for exactly one authorized active store.

    Search supports product name, description, Salla product ID, variant name,
    SKU and barcode. A managed key with products.read and explicit store scope
    is mandatory; no all-stores query is allowed.
    """
    _require_agent_api_key_scope(api_key, store_id=store_id, permission="products.read")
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




def _normalize_phone(phone: str, country: str | None = None) -> tuple[str, set[str]]:
    """Parse a phone number and return E.164 plus safe stored-number variants.

    International numbers should include a leading + (or 00) country calling
    code. National-format input is parsed using the supplied ISO 3166-1 alpha-2
    country; SA remains the compatibility default for existing Saudi workflows.
    """
    normalized = "".join(
        str(unicodedata.digit(character))
        if character.isdecimal()
        else character
        for character in phone.strip()
        if character.isdecimal() or character == "+"
    )
    if not normalized or normalized.count("+") > 1 or ("+" in normalized and not normalized.startswith("+")):
        raise HTTPException(status_code=422, detail="Phone must be a valid international phone number")

    if normalized.startswith("00"):
        normalized = "+" + normalized[2:]

    region = (country or "SA").strip().upper()
    if len(region) != 2 or phonenumbers.country_code_for_region(region) == 0:
        raise HTTPException(status_code=422, detail="country must be a supported two-letter ISO country code")

    # Preserve compatibility with older Saudi integrations that sent the
    # country calling code without '+' and occasionally duplicated the trunk 0.
    if region == "SA" and not normalized.startswith("+"):
        if normalized.startswith("9660"):
            normalized = "+966" + normalized[4:]
        elif normalized.startswith("966"):
            normalized = "+" + normalized

    try:
        parsed = phonenumbers.parse(normalized, region)
    except phonenumbers.NumberParseException as exc:
        raise HTTPException(
            status_code=422,
            detail="Phone must be a valid international phone number; include country when using national format",
        ) from exc

    if not phonenumbers.is_valid_number(parsed):
        raise HTTPException(
            status_code=422,
            detail="Phone must be a valid international phone number; include country when using national format",
        )

    e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    # Salla data may contain E.164, 00-prefixed international, or national
    # formatting. National variants are interpreted in the requested region.
    national = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL)
    variants = {
        "".join(character for character in value if character.isdecimal())
        for value in (e164, national, phonenumbers.national_significant_number(parsed), "00" + e164[1:])
    }
    return e164, {value for value in variants if value}


@router.get("/customers/by-phone")
def get_customer_by_phone(
    store_id: UUID = Query(..., description="Internal Salla Manager store UUID"),
    phone: str = Query(..., min_length=5, max_length=30, description="Phone in international format or national format with country"),
    country: str | None = Query(default=None, min_length=2, max_length=2, description="ISO 3166-1 alpha-2 country code for national-format phone input; defaults to SA for backward compatibility"),
    api_key: APIKey = Depends(verify_managed_agent_api_key),
    db: Session = Depends(get_db),
) -> dict:
    """Find one customer by international phone number in one authorized store."""
    _require_agent_api_key_scope(api_key, store_id=store_id, permission="customers.read")

    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    normalized_phone, phone_variants = _normalize_phone(phone, country)
    stored_digits = func.regexp_replace(Customer.mobile, "[^0-9]", "", "g")
    matches = db.scalars(
        select(Customer).where(
            Customer.store_id == store_id,
            stored_digits.in_(sorted(phone_variants)),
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
