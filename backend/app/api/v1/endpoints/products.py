"""Store-scoped product catalog read APIs."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import Product, ProductVariant, Store, User
from app.services.authorization import require_store_permission

router = APIRouter(prefix="/stores/{store_id}/products", tags=["products"])


def _product_payload(product: Product) -> dict:
    """Build an explicit response; never serialize ORM internals."""
    variants = []
    for variant in product.variants:
        inventory = variant.inventory
        variants.append({
            "id": str(variant.id),
            "salla_variant_id": variant.salla_variant_id,
            "sku": variant.sku,
            "barcode": variant.barcode,
            "name": variant.name,
            "price": str(variant.price) if variant.price is not None else None,
            "options": variant.options or {},
            "inventory": ({
                "quantity": inventory.quantity,
                "reserved_quantity": inventory.reserved_quantity,
                "available_quantity": (
                    None if inventory.is_unlimited
                    else inventory.quantity - inventory.reserved_quantity
                ),
                "is_unlimited": inventory.is_unlimited,
                "updated_at": inventory.updated_at.isoformat() if inventory.updated_at else None,
            } if inventory else None),
        })
    return {
        "id": str(product.id),
        "salla_product_id": product.salla_product_id,
        "name": product.name,
        "description": product.description,
        "product_type": product.product_type,
        "status": product.status,
        "is_active": product.is_active,
        "metadata": product.metadata_json or {},
        "variants": variants,
        "created_at": product.created_at.isoformat() if product.created_at else None,
        "updated_at": product.updated_at.isoformat() if product.updated_at else None,
    }


def _base_statement(store_id: UUID):
    return (
        select(Product)
        .where(Product.store_id == store_id)
        .options(
            selectinload(Product.variants).selectinload(ProductVariant.inventory)
        )
    )


@router.get("")
def list_products(
    store_id: UUID,
    q: str | None = Query(default=None, min_length=1, max_length=200),
    status_filter: str | None = Query(default=None, alias="status", min_length=1, max_length=50),
    is_active: bool | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return a paginated catalog limited to the requested authorized store."""
    require_store_permission(
        db, user=user, store_id=store_id, permission_key="products.read"
    )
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
    if is_active is not None:
        filters.append(Product.is_active.is_(is_active))

    count = db.scalar(
        select(__import__("sqlalchemy").func.count(Product.id)).where(*filters)
    ) or 0
    products = db.scalars(
        _base_statement(store_id)
        .where(*filters)
        .order_by(Product.name.asc(), Product.id.asc())
        .offset(offset)
        .limit(limit)
    ).unique().all()
    return {
        "store_id": str(store_id),
        "items": [_product_payload(product) for product in products],
        "pagination": {
            "limit": limit,
            "offset": offset,
            "total": int(count),
            "has_more": offset + len(products) < count,
        },
    }


@router.get("/{product_id}")
def get_product(
    store_id: UUID,
    product_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return one product and its variants, with strict store scoping."""
    require_store_permission(
        db, user=user, store_id=store_id, permission_key="products.read"
    )
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")

    product = db.scalar(
        _base_statement(store_id).where(
            Product.id == product_id,
            Product.store_id == store_id,
        )
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return _product_payload(product)
