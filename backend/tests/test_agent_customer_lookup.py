"""Customer lookup AI-agent input and route contract tests."""
import pytest
from fastapi import HTTPException

from app.api.v1.endpoints.agent import _normalize_phone
from app.main import app


@pytest.mark.parametrize(
    ("phone", "country", "expected"),
    [
        ("0501234567", "SA", "+966501234567"),
        ("501234567", "SA", "+966501234567"),
        ("+966 50 123 4567", None, "+966501234567"),
        ("00966-50-123-4567", None, "+966501234567"),
        ("966501234567", "SA", "+966501234567"),
        ("9660501234567", "SA", "+966501234567"),
        ("009660501234567", "SA", "+966501234567"),
        ("+966 (50) 123-4567", None, "+966501234567"),
        ("٠٥٠١٢٣٤٥٦٧", "SA", "+966501234567"),
        ("+٩٦٦ ٥٠ ١٢٣ ٤٥٦٧", None, "+966501234567"),
        ("2025550123", "US", "+12025550123"),
        ("+1 202-555-0123", None, "+12025550123"),
        ("020 7031 3000", "GB", "+442070313000"),
        ("+49 30 901820", None, "+4930901820"),
        ("9876543210", "IN", "+919876543210"),
        ("02 9374 4000", "AU", "+61293744000"),
    ],
)
def test_international_phone_formats_normalize_to_e164(phone, country, expected):
    normalized, variants = _normalize_phone(phone, country)
    assert normalized == expected
    assert expected.lstrip("+") in variants


@pytest.mark.parametrize(
    ("phone", "country"),
    [
        ("not-a-phone", "US"),
        ("123", "SA"),
        ("050123456", "SA"),
        ("2025550123", "XX"),
        ("+999123456789", None),
        ("++12025550123", None),
    ],
)
def test_invalid_phone_or_country_is_rejected(phone, country):
    with pytest.raises(HTTPException) as exc:
        _normalize_phone(phone, country)
    assert exc.value.status_code == 422


def test_customer_lookup_agent_route_is_registered_with_required_inputs():
    operation = app.openapi()["paths"]["/api/v1/agent/customers/by-phone"]["get"]
    parameters = {item["name"]: item for item in operation["parameters"]}
    assert {"store_id", "phone", "country", "X-API-Key"}.issubset(parameters)
    assert parameters["store_id"]["required"] is True
    assert parameters["phone"]["required"] is True
    assert parameters["country"]["required"] is False
    assert parameters["X-API-Key"]["in"] == "header"
