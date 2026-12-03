"""API registration smoke tests; these do not connect to PostgreSQL."""
from app.main import app


def test_expected_phase_two_routes_are_registered() -> None:
    paths = app.openapi()["paths"]
    expected = {
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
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
