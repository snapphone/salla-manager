"""Managed API-key authorization tests for agent endpoints."""
import uuid

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints.agent import _require_agent_api_key_scope
from app.main import app
from app.models.api_key import APIKey


def _key(*, scopes=None, store_ids=None):
    return APIKey(
        name="test",
        key_prefix="sm_live_test",
        key_hash="0" * 64,
        scopes=scopes or [],
        store_ids=store_ids or [],
    )


def test_agent_products_requires_managed_key_header():
    operation = app.openapi()["paths"]["/api/v1/agent/products"]["get"]
    parameters = {item["name"]: item for item in operation["parameters"]}
    assert "X-API-Key" in parameters
    assert parameters["store_id"]["required"] is True


def test_agent_products_requires_products_read_scope():
    store_id = uuid.uuid4()
    with pytest.raises(HTTPException) as exc:
        _require_agent_api_key_scope(
            _key(scopes=["customers.read"], store_ids=[str(store_id)]),
            store_id=store_id,
            permission="products.read",
        )
    assert exc.value.status_code == 403


def test_agent_products_rejects_store_outside_key_scope():
    store_id = uuid.uuid4()
    with pytest.raises(HTTPException) as exc:
        _require_agent_api_key_scope(
            _key(scopes=["products.read"], store_ids=[str(uuid.uuid4())]),
            store_id=store_id,
            permission="products.read",
        )
    assert exc.value.status_code == 403


def test_agent_products_accepts_explicit_products_scope_and_store():
    store_id = uuid.uuid4()
    _require_agent_api_key_scope(
        _key(scopes=["products.read"], store_ids=[str(store_id)]),
        store_id=store_id,
        permission="products.read",
    )
