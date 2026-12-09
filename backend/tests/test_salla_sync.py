"""Pure payload validation tests for Salla synchronization."""
from datetime import timezone
from decimal import Decimal

import pytest

from app.services.salla_sync import _data_rows, _decimal, _integer, _parse_remote_date
from app.services.salla_scopes import has_salla_scope


def test_salla_page_payload_requires_data_list() -> None:
    rows, pagination = _data_rows({
        "success": True,
        "data": [{"id": 10}],
        "pagination": {"totalPages": 1},
    })
    assert rows == [{"id": 10}]
    assert pagination["totalPages"] == 1


@pytest.mark.parametrize("payload", [None, [], {"success": False, "data": []}, {"data": "bad"}])
def test_invalid_salla_page_payload_is_rejected(payload) -> None:
    with pytest.raises(ValueError):
        _data_rows(payload)


def test_decimal_parser_accepts_salla_amount_objects() -> None:
    assert _decimal({"amount": "19.950"}) == Decimal("19.950")
    assert _decimal({"amount": "NaN"}) is None
    assert _decimal(True) is None


def test_integer_parser_rejects_negative_and_boolean_values() -> None:
    assert _integer("12") == 12
    assert _integer(-1) is None
    assert _integer(True) is None


def test_remote_datetime_respects_merchant_timezone() -> None:
    value = _parse_remote_date({
        "date": "2026-12-03 12:00:00",
        "timezone": "Asia/Riyadh",
    })
    assert value is not None
    assert value.tzinfo == timezone.utc
    assert value.hour == 9



def test_read_write_customer_scope_grants_read_access() -> None:
    assert has_salla_scope(["offline_access", "customers.read_write"], "customers.read")


def test_unrelated_read_write_scope_does_not_grant_customer_read() -> None:
    assert not has_salla_scope(["offline_access", "products.read_write"], "customers.read")


def test_exact_customer_read_scope_is_accepted() -> None:
    assert has_salla_scope(["customers.read"], "customers.read")
