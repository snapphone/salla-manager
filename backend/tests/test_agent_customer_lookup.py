"""Customer lookup AI-agent input and route contract tests."""
import pytest
from fastapi import HTTPException

from app.api.v1.endpoints.agent import _normalize_saudi_mobile
from app.main import app


@pytest.mark.parametrize(
    ("phone", "expected"),
    [
        ("0501234567", "966501234567"),
        ("501234567", "966501234567"),
        ("+966 50 123 4567", "966501234567"),
        ("00966-50-123-4567", "966501234567"),
        ("966501234567", "966501234567"),
        ("9660501234567", "966501234567"),
        ("009660501234567", "966501234567"),
        ("+966 (50) 123-4567", "966501234567"),
        ("٠٥٠١٢٣٤٥٦٧", "966501234567"),
        ("+٩٦٦ ٥٠ ١٢٣ ٤٥٦٧", "966501234567"),
    ],
)
def test_saudi_mobile_formats_normalize_to_one_value(phone, expected):
    assert _normalize_saudi_mobile(phone) == expected


@pytest.mark.parametrize(
    "phone",
    ["1234567890", "966401234567", "050123456", "not-a-phone", "123"],
)
def test_invalid_or_non_mobile_phone_is_rejected(phone):
    with pytest.raises(HTTPException) as exc:
        _normalize_saudi_mobile(phone)
    assert exc.value.status_code == 422


def test_customer_lookup_agent_route_is_registered_with_required_inputs():
    operation = app.openapi()["paths"]["/api/v1/agent/customers/by-phone"]["get"]
    parameters = {item["name"]: item for item in operation["parameters"]}
    assert {"store_id", "phone", "X-API-Key"}.issubset(parameters)
    assert parameters["store_id"]["required"] is True
    assert parameters["phone"]["required"] is True
    assert parameters["X-API-Key"]["in"] == "header"
