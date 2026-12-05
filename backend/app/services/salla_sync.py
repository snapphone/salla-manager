"""Idempotent Salla-to-local synchronization services.

Only allowlisted fields are persisted from remote payloads. API responses are
validated before writes; pages are committed independently so a transient
failure does not discard already synchronized pages.
"""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Customer, Inventory, InventoryMovement, Order, OrderItem, Product, ProductVariant,
    Store, StoreConnection, SyncJob, SyncLog,
)
from app.services.salla_client import salla_api_request


PER_PAGE = 30
MAX_PAGES = 10000


def _data_rows(payload: Any) -> tuple[list[dict], dict]:
    if not isinstance(payload, dict) or payload.get("success") is False:
        raise ValueError("Salla returned an unsuccessful response")
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise ValueError("Salla response did not contain a data list")
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("Salla response contained an invalid record")
    pagination = payload.get("pagination")
    return rows, pagination if isinstance(pagination, dict) else {}


def _pages(db: Session, job: SyncJob, path: str):
    page = 1
    while page <= MAX_PAGES:
        payload = salla_api_request(
            db,
            connection_id=_connection_id(db, job.store_id),
            method="GET",
            path=path,
            params={"page": page, "per_page": PER_PAGE},
        )
        rows, pagination = _data_rows(payload)
        yield page, rows
        total_pages = pagination.get("totalPages")
        if isinstance(total_pages, int):
            if page >= total_pages:
                break
        elif len(rows) < PER_PAGE:
            break
        page += 1
    else:
        raise ValueError("Salla pagination exceeded the safety limit")


def _connection_id(db: Session, store_id):
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise ValueError("Store is inactive or no longer exists")
    connection = db.scalar(
        select(StoreConnection).where(
            StoreConnection.store_id == store_id,
            StoreConnection.provider == "salla",
        )
    )
    if connection is None or connection.status != "connected":
        raise ValueError("Store does not have an active Salla connection")
    return connection.id


def _log(db: Session, job: SyncJob, message: str, details: dict | None = None) -> None:
    db.add(SyncLog(
        store_id=job.store_id,
        job_id=job.id,
        level="info",
        message=message[:500],
        details=details or {},
    ))


def _external_id(value: Any) -> str | None:
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        result = str(value).strip()
        return result[:100] if result else None
    return None


def _decimal(value: Any) -> Decimal | None:
    if isinstance(value, dict):
        value = value.get("amount")
    if value is None or isinstance(value, bool):
        return None
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def _integer(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = int(value)
        return result if result >= 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _parse_remote_date(value: Any) -> datetime | None:
    if isinstance(value, dict):
        date_text = value.get("date")
        timezone_name = value.get("timezone")
    else:
        date_text = value
        timezone_name = None
    if not isinstance(date_text, str) or not date_text.strip():
        return None
    try:
        parsed = datetime.fromisoformat(date_text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        try:
            parsed = parsed.replace(tzinfo=ZoneInfo(timezone_name)) if isinstance(timezone_name, str) else parsed.replace(tzinfo=timezone.utc)
        except ZoneInfoNotFoundError:
            parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _sync_products(db: Session, job: SyncJob) -> int:
    processed = 0
    for page, rows in _pages(db, job, "/products"):
        for raw in rows:
            external_id = _external_id(raw.get("id"))
            name = raw.get("name")
            if external_id is None or not isinstance(name, str) or not name.strip():
                continue
            product = db.scalar(select(Product).where(
                Product.store_id == job.store_id,
                Product.salla_product_id == external_id,
            ))
            status_value = raw.get("status")
            status = str(status_value)[:50] if status_value is not None else "unknown"
            is_active = raw.get("is_available")
            if not isinstance(is_active, bool):
                is_active = status.lower() not in {"hidden", "deleted", "inactive"}
            metadata = {
                key: raw[key] for key in (
                    "thumbnail", "main_image", "url", "price", "quantity",
                    "unlimited_quantity", "updated_at", "type",
                ) if key in raw
            }
            if product is None:
                product = Product(
                    store_id=job.store_id,
                    salla_product_id=external_id,
                    name=name.strip()[:500],
                    description=raw.get("description") if isinstance(raw.get("description"), str) else None,
                    product_type=str(raw.get("type"))[:50] if raw.get("type") is not None else None,
                    status=status,
                    is_active=is_active,
                    metadata_json=metadata,
                )
                db.add(product)
                db.flush()
            else:
                product.name = name.strip()[:500]
                product.description = raw.get("description") if isinstance(raw.get("description"), str) else None
                product.product_type = str(raw.get("type"))[:50] if raw.get("type") is not None else None
                product.status = status
                product.is_active = is_active
                product.metadata_json = metadata

            skus = raw.get("skus")
            valid_skus = [sku for sku in skus if isinstance(sku, dict) and _external_id(sku.get("id"))] if isinstance(skus, list) else []
            if not valid_skus:
                valid_skus = [{
                    "id": f"{external_id}:base",
                    "sku": raw.get("sku"),
                    "barcode": raw.get("gtin"),
                    "price": raw.get("price"),
                    "related_options": [],
                    "related_option_values": [],
                    "stock_quantity": raw.get("quantity"),
                    "unlimited_quantity": raw.get("unlimited_quantity"),
                }]
            for sku in valid_skus:
                variant_external_id = _external_id(sku.get("id"))
                variant = db.scalar(select(ProductVariant).where(
                    ProductVariant.store_id == job.store_id,
                    ProductVariant.salla_variant_id == variant_external_id,
                ))
                price = _decimal(sku.get("price"))
                option_data = {
                    "related_options": sku.get("related_options", []) if isinstance(sku.get("related_options"), list) else [],
                    "related_option_values": sku.get("related_option_values", []) if isinstance(sku.get("related_option_values"), list) else [],
                }
                if variant is None:
                    variant = ProductVariant(
                        store_id=job.store_id,
                        product_id=product.id,
                        salla_variant_id=variant_external_id,
                        sku=str(sku.get("sku"))[:150] if sku.get("sku") is not None else None,
                        barcode=str(sku.get("barcode"))[:150] if sku.get("barcode") is not None else None,
                        name=None,
                        price=price,
                        options=option_data,
                    )
                    db.add(variant)
                else:
                    variant.product_id = product.id
                    variant.sku = str(sku.get("sku"))[:150] if sku.get("sku") is not None else None
                    variant.barcode = str(sku.get("barcode"))[:150] if sku.get("barcode") is not None else None
                    variant.price = price
                    variant.options = option_data
        processed += len(rows)
        job.records_processed += len(rows)
        job.cursor = {"resource": "products", "page": page}
        _log(db, job, "Products page synchronized", {"page": page, "records": len(rows)})
        db.commit()
    return processed


def _sync_inventory(db: Session, job: SyncJob) -> int:
    # Product/variant identifiers must exist before quantity rows are reconciled.
    if not db.scalar(select(Product.id).where(Product.store_id == job.store_id).limit(1)):
        _sync_products(db, job)
    processed = 0
    for page, rows in _pages(db, job, "/products/quantities"):
        for raw in rows:
            product_external_id = _external_id(raw.get("id"))
            sku_external_id = _external_id(raw.get("sku_id"))
            if product_external_id is None:
                continue
            product = db.scalar(select(Product).where(
                Product.store_id == job.store_id,
                Product.salla_product_id == product_external_id,
            ))
            if product is None:
                continue
            variant_external_id = sku_external_id or f"{product_external_id}:base"
            variant = db.scalar(select(ProductVariant).where(
                ProductVariant.store_id == job.store_id,
                ProductVariant.salla_variant_id == variant_external_id,
                ProductVariant.product_id == product.id,
            ))
            if variant is None:
                continue
            inventory = db.scalar(select(Inventory).where(
                Inventory.store_id == job.store_id,
                Inventory.variant_id == variant.id,
            ).with_for_update())
            if raw.get("unlimited_quantity") is True:
                if inventory is None:
                    db.add(Inventory(
                        store_id=job.store_id,
                        variant_id=variant.id,
                        quantity=0,
                        is_unlimited=True,
                    ))
                else:
                    inventory.is_unlimited = True
                continue
            quantity = _integer(raw.get("quantity"))
            if quantity is None:
                continue
            if inventory is None:
                inventory = Inventory(
                    store_id=job.store_id,
                    variant_id=variant.id,
                    quantity=quantity,
                    is_unlimited=False,
                )
                db.add(inventory)
                delta = quantity
            else:
                delta = quantity if inventory.is_unlimited else quantity - inventory.quantity
                inventory.quantity = quantity
                inventory.is_unlimited = False
            if delta:
                db.add(InventoryMovement(
                    store_id=job.store_id,
                    variant_id=variant.id,
                    quantity_delta=delta,
                    reason="salla_sync",
                    reference_type="sync_job",
                    reference_id=str(job.id),
                    note="Quantity reconciled from Salla",
                ))
        processed += len(rows)
        job.records_processed += len(rows)
        job.cursor = {"resource": "inventory", "page": page}
        _log(db, job, "Inventory page reconciled", {"page": page, "records": len(rows)})
        db.commit()
    return processed


def _upsert_customer(db: Session, store_id, raw: dict) -> Customer | None:
    customer_id = _external_id(raw.get("id"))
    if customer_id is None:
        return None
    first = raw.get("first_name")
    last = raw.get("last_name")
    full_name = raw.get("name")
    if not isinstance(full_name, str):
        full_name = " ".join(part.strip() for part in (first, last) if isinstance(part, str) and part.strip())
    customer = db.scalar(select(Customer).where(
        Customer.store_id == store_id,
        Customer.salla_customer_id == customer_id,
    ))
    email = raw.get("email") if isinstance(raw.get("email"), str) else None
    mobile = raw.get("mobile")
    if mobile is not None:
        mobile = str(mobile)[:50]
    if customer is None:
        customer = Customer(
            store_id=store_id,
            salla_customer_id=customer_id,
            name=full_name[:300] if isinstance(full_name, str) and full_name else None,
            email=email[:320] if email else None,
            mobile=mobile,
        )
        db.add(customer)
        db.flush()
    else:
        if isinstance(full_name, str) and full_name.strip():
            customer.name = full_name.strip()[:300]
        if "email" in raw:
            customer.email = email[:320] if email else None
        if "mobile" in raw:
            customer.mobile = mobile
    return customer


def _has_effective_scope(granted_scopes: list[str] | None, required_scope: str) -> bool:
    """Treat a matching read_write scope as granting its corresponding read scope."""
    scopes = set(granted_scopes or [])
    if required_scope in scopes:
        return True
    if required_scope.endswith(".read"):
        return f"{required_scope[:-len('.read')]}.read_write" in scopes
    return False


def _sync_customers(db: Session, job: SyncJob) -> int:
    connection = db.scalar(select(StoreConnection).where(
        StoreConnection.store_id == job.store_id,
        StoreConnection.provider == "salla",
    ))
    if connection is None or not _has_effective_scope(connection.granted_scopes, "customers.read"):
        job.cursor = {"resource": "customers", "skipped": "customers.read scope not granted"}
        db.add(SyncLog(
            store_id=job.store_id,
            job_id=job.id,
            level="warning",
            message="Customer synchronization skipped because customers.read was not granted",
            details={"missing_scope": "customers.read"},
        ))
        db.commit()
        return 0
    processed = 0
    for page, rows in _pages(db, job, "/customers"):
        for raw in rows:
            _upsert_customer(db, job.store_id, raw)
        processed += len(rows)
        job.records_processed += len(rows)
        job.cursor = {"resource": "customers", "page": page}
        _log(db, job, "Customers page synchronized", {"page": page, "records": len(rows)})
        db.commit()
    return processed


def _sync_order_items(db: Session, job: SyncJob, order: Order) -> int:
    payload = salla_api_request(
        db,
        connection_id=_connection_id(db, job.store_id),
        method="GET",
        path="/orders/items",
        params={"order_id": order.salla_order_id},
    )
    rows, _ = _data_rows(payload)
    seen_ids: set[str] = set()
    for raw in rows:
        item_id = _external_id(raw.get("id"))
        name = raw.get("name")
        quantity = _integer(raw.get("quantity"))
        amounts = raw.get("amounts")
        total = _decimal(amounts.get("total")) if isinstance(amounts, dict) else None
        if item_id is None or not isinstance(name, str) or not name.strip():
            continue
        if quantity is None or quantity < 1 or total is None:
            continue
        seen_ids.add(item_id)
        sku_value = raw.get("sku")
        sku = str(sku_value)[:150] if sku_value is not None else None
        variant_id = None
        if sku:
            matching_variants = db.scalars(select(ProductVariant.id).where(
                ProductVariant.store_id == job.store_id,
                ProductVariant.sku == sku,
            ).limit(2)).all()
            if len(matching_variants) == 1:
                variant_id = matching_variants[0]
        unit_price = total / Decimal(quantity)
        item = db.scalar(select(OrderItem).where(
            OrderItem.store_id == job.store_id,
            OrderItem.order_id == order.id,
            OrderItem.salla_item_id == item_id,
        ))
        if item is None:
            item = OrderItem(
                store_id=job.store_id,
                order_id=order.id,
                salla_item_id=item_id,
                product_variant_id=variant_id,
                product_name=name.strip()[:500],
                sku=sku,
                quantity=quantity,
                unit_price=unit_price,
                total_price=total,
            )
            db.add(item)
        else:
            item.product_variant_id = variant_id
            item.product_name = name.strip()[:500]
            item.sku = sku
            item.quantity = quantity
            item.unit_price = unit_price
            item.total_price = total

    if rows and len(seen_ids) == len(rows):
        existing = db.scalars(select(OrderItem).where(
            OrderItem.store_id == job.store_id,
            OrderItem.order_id == order.id,
        )).all()
        for item in existing:
            if item.salla_item_id and item.salla_item_id not in seen_ids:
                db.delete(item)
    elif not rows:
        db.query(OrderItem).filter(
            OrderItem.store_id == job.store_id,
            OrderItem.order_id == order.id,
        ).delete(synchronize_session=False)
    return len(rows)


def _sync_orders(db: Session, job: SyncJob) -> int:
    processed = 0
    store = db.get(Store, job.store_id)
    if store is None:
        raise ValueError("Store no longer exists")
    for page, rows in _pages(db, job, "/orders"):
        for raw in rows:
            external_id = _external_id(raw.get("id"))
            total = raw.get("total")
            amount = _decimal(total)
            if external_id is None or amount is None:
                continue
            customer_raw = raw.get("customer")
            customer = _upsert_customer(db, job.store_id, customer_raw) if isinstance(customer_raw, dict) else None
            status_raw = raw.get("status")
            if isinstance(status_raw, dict):
                status = status_raw.get("slug") or status_raw.get("name") or "unknown"
            else:
                status = status_raw or "unknown"
            date_value = raw.get("date") or raw.get("created_at")
            placed_at = _parse_remote_date(date_value)
            currency = total.get("currency") if isinstance(total, dict) else None
            currency_code = str(currency).upper()[:3] if isinstance(currency, str) and len(currency) == 3 else store.currency_code
            items_preview = []
            items = raw.get("items")
            if isinstance(items, list):
                for item in items[:100]:
                    if isinstance(item, dict):
                        label = item.get("name")
                        quantity = _integer(item.get("quantity"))
                        if isinstance(label, str) and quantity is not None:
                            items_preview.append({"name": label[:300], "quantity": quantity})
            safe_metadata = {
                "reference_id": raw.get("reference_id"),
                "payment_method": raw.get("payment_method"),
                "is_pending_payment": raw.get("is_pending_payment"),
                "items_preview": items_preview,
            }
            safe_metadata = {key: value for key, value in safe_metadata.items() if value is not None}
            order = db.scalar(select(Order).where(
                Order.store_id == job.store_id,
                Order.salla_order_id == external_id,
            ))
            if order is None:
                order = Order(
                    store_id=job.store_id,
                    salla_order_id=external_id,
                    customer_id=customer.id if customer else None,
                    status=str(status)[:80],
                    currency_code=currency_code,
                    total_amount=amount,
                    placed_at=placed_at,
                    source_updated_at=_parse_remote_date(raw.get("updated_at")),
                    metadata_json=safe_metadata,
                )
                db.add(order)
                db.flush()
            else:
                if customer is not None:
                    order.customer_id = customer.id
                order.status = str(status)[:80]
                order.currency_code = currency_code
                order.total_amount = amount
                if placed_at is not None:
                    order.placed_at = placed_at
                updated_at = _parse_remote_date(raw.get("updated_at"))
                if updated_at is not None:
                    order.source_updated_at = updated_at
                order.metadata_json = safe_metadata
            job.records_processed += _sync_order_items(db, job, order)
        processed += len(rows)
        job.records_processed += len(rows)
        job.cursor = {"resource": "orders", "page": page}
        _log(db, job, "Orders page synchronized", {"page": page, "records": len(rows)})
        db.commit()
    return processed


def run_sync_job(db: Session, job: SyncJob) -> None:
    """Run one queued sync job. The caller owns retry/status transitions."""
    if job.job_type == "products":
        _sync_products(db, job)
    elif job.job_type == "inventory":
        _sync_products(db, job)
        _sync_inventory(db, job)
    elif job.job_type == "customers":
        _sync_customers(db, job)
    elif job.job_type == "orders":
        _sync_orders(db, job)
    elif job.job_type == "all":
        _sync_products(db, job)
        _sync_inventory(db, job)
        _sync_customers(db, job)
        _sync_orders(db, job)
    else:
        raise ValueError("Unsupported synchronization job type")
