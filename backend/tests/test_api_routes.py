"""API registration and request validation smoke tests."""
import pytest
from pydantic import ValidationError

from app.api.v1.endpoints.inventory import InventoryAdjustmentRequest
from app.api.v1.endpoints.webhooks import _effective_salla_scopes
from app.main import app


def test_expected_phase_two_routes_are_registered() -> None:
    paths = app.openapi()["paths"]
    expected = {
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/api-keys",
        "/api/v1/api-keys/{key_id}/revoke",
        "/api/v1/api-keys/{key_id}/rotate",
        "/api/v1/team",
        "/api/v1/team/roles",
        "/api/v1/stores",
        "/api/v1/stores/{store_id}/connection",
        "/api/v1/audit-logs",
        "/api/v1/stores/{store_id}/products",
        "/api/v1/stores/{store_id}/products/{product_id}",
        "/api/v1/stores/{store_id}/inventory",
        "/api/v1/stores/{store_id}/inventory/{variant_id}/adjustments",
        "/api/v1/stores/{store_id}/orders",
        "/api/v1/stores/{store_id}/customers",
        "/api/v1/webhooks/salla",
        "/api/v1/webhooks/events",
        "/api/v1/stores/{store_id}/sync-jobs",
        "/api/v1/stores/{store_id}/sync-jobs/{job_id}",
        "/api/v1/analytics/summary",
    }
    assert expected.issubset(paths.keys())


def test_openapi_operation_ids_are_unique() -> None:
    operation_ids = [
        operation["operationId"]
        for path_item in app.openapi()["paths"].values()
        for operation in path_item.values()
        if isinstance(operation, dict) and "operationId" in operation
    ]
    assert len(operation_ids) == len(set(operation_ids))


@pytest.mark.parametrize("delta", [1, -1, 1_000_000, -1_000_000])
def test_inventory_adjustment_accepts_nonzero_bounded_delta(delta: int) -> None:
    request = InventoryAdjustmentRequest(quantity_delta=delta, reason="stock count")
    assert request.quantity_delta == delta


@pytest.mark.parametrize("delta", [1_000_001, -1_000_001])
def test_inventory_adjustment_rejects_out_of_range_delta(delta: int) -> None:
    with pytest.raises(ValidationError):
        InventoryAdjustmentRequest(quantity_delta=delta, reason="stock count")


def test_inventory_adjustment_rejects_zero_delta() -> None:
    with pytest.raises(ValidationError):
        InventoryAdjustmentRequest(quantity_delta=0, reason="stock count")



def test_salla_read_write_scopes_grant_read_access() -> None:
    granted = {"offline_access", "products.read_write", "orders.read_write"}
    effective = _effective_salla_scopes(granted)
    assert {"offline_access", "products.read", "orders.read"}.issubset(effective)


def test_salla_read_write_scope_does_not_grant_unrelated_permissions() -> None:
    effective = _effective_salla_scopes({"offline_access", "products.read_write"})
    assert "products.read" in effective
    assert "orders.read" not in effective
