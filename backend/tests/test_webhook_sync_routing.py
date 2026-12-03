"""Webhook payload retention and event-to-sync routing tests."""
from app.api.v1.endpoints.webhooks import _event_sync_type, _safe_event_payload


def test_webhook_payload_allowlist_drops_tokens_and_customer_pii() -> None:
    result = _safe_event_payload(
        "order.updated",
        "merchant-1",
        {
            "id": 123,
            "order_id": 456,
            "access_token": "must-not-persist",
            "refresh_token": "must-not-persist",
            "email": "customer@example.com",
            "mobile": "0500000000",
            "customer": {"name": "Private Customer"},
            "status": {"slug": "completed", "name": "Completed"},
        },
    )
    assert result == {
        "event": "order.updated",
        "merchant": "merchant-1",
        "data": {"id": 123, "order_id": 456, "status": "completed"},
    }


def test_store_events_map_to_the_correct_sync_job() -> None:
    assert _event_sync_type("order.created") == "orders"
    assert _event_sync_type("product.quantity.low") == "inventory"
    assert _event_sync_type("product.price.updated") == "products"
    assert _event_sync_type("customer.updated") == "customers"
    assert _event_sync_type("store.updated") is None
