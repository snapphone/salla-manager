"""Route contract tests for store-scoped marketing detail endpoints."""
from types import SimpleNamespace
from uuid import uuid4

from app.api.v1.endpoints import marketing


def test_coupon_details_uses_store_scoped_salla_path(monkeypatch):
    store_id = uuid4()
    expected = {"data": {"id": 123, "code": "TEST"}}
    calls = []

    def fake_request(db, user, received_store_id, **kwargs):
        calls.append((received_store_id, kwargs))
        return expected

    monkeypatch.setattr(marketing, "_request", fake_request)
    result = marketing.coupon_details(
        store_id=store_id,
        coupon_id=123,
        user=SimpleNamespace(),
        db=SimpleNamespace(),
    )

    assert result == expected
    assert calls == [(store_id, {
        "resource": "coupons",
        "method": "GET",
        "path": "coupons/123",
    })]


def test_special_offer_details_uses_store_scoped_salla_path(monkeypatch):
    store_id = uuid4()
    expected = {"data": {"id": 456, "name": "TEST OFFER"}}
    calls = []

    def fake_request(db, user, received_store_id, **kwargs):
        calls.append((received_store_id, kwargs))
        return expected

    monkeypatch.setattr(marketing, "_request", fake_request)
    result = marketing.special_offer_details(
        store_id=store_id,
        offer_id=456,
        user=SimpleNamespace(),
        db=SimpleNamespace(),
    )

    assert result == expected
    assert calls == [(store_id, {
        "resource": "specialoffers",
        "method": "GET",
        "path": "specialoffers/456",
    })]
