from types import SimpleNamespace
from uuid import uuid4

from app.api.v1.endpoints import salla_connections


class FakeRequest:
    client = SimpleNamespace(host="127.0.0.1")
    headers = {"user-agent": "pytest"}


class FakeDB:
    def __init__(self, scalar_values=None):
        self.scalar_values = list(scalar_values or [])
        self.added = []
        self.deleted = []
        self.committed = False
        self.flushed = False

    def scalar(self, statement):
        return self.scalar_values.pop(0) if self.scalar_values else None

    def add(self, value):
        self.added.append(value)

    def delete(self, value):
        self.deleted.append(value)

    def flush(self):
        self.flushed = True

    def commit(self):
        self.committed = True


def test_reauthorization_returns_official_easy_mode_install_url(monkeypatch):
    store_id = uuid4()
    store = SimpleNamespace(id=store_id, salla_store_id="merchant-123")
    user = SimpleNamespace(id=uuid4())
    db = FakeDB()
    monkeypatch.setattr(salla_connections, "_authorized_store", lambda *_: store)
    monkeypatch.setattr(salla_connections.settings, "salla_app_id", "app-123")

    result = salla_connections.start_salla_reauthorization(
        store_id, FakeRequest(), user, db
    )

    assert result["authorization_url"] == "https://s.salla.sa/apps/install/app-123"
    assert result["flow"] == "easy_mode"
    assert db.flushed
    assert db.committed


def test_reauthorization_fails_closed_without_app_id(monkeypatch):
    store_id = uuid4()
    store = SimpleNamespace(id=store_id, salla_store_id="merchant-123")
    monkeypatch.setattr(salla_connections, "_authorized_store", lambda *_: store)
    monkeypatch.setattr(salla_connections.settings, "salla_app_id", None)

    from fastapi import HTTPException
    import pytest

    with pytest.raises(HTTPException) as exc:
        salla_connections.start_salla_reauthorization(
            store_id, FakeRequest(), SimpleNamespace(id=uuid4()), FakeDB()
        )
    assert exc.value.status_code == 503


def test_disconnect_deletes_only_oauth_credentials_and_keeps_connection(monkeypatch):
    store_id = uuid4()
    store = SimpleNamespace(id=store_id, salla_store_id="merchant-123")
    connection = SimpleNamespace(id=uuid4(), status="connected")
    credential = SimpleNamespace(connection_id=connection.id)
    db = FakeDB([connection, credential])
    monkeypatch.setattr(salla_connections, "_authorized_store", lambda *_: store)

    result = salla_connections.disconnect_salla_connection(
        store_id, FakeRequest(), SimpleNamespace(id=uuid4()), db
    )

    assert result["connected"] is False
    assert result["status"] == "disconnected"
    assert result["merchant_uninstall_required"] is True
    assert connection.status == "disconnected"
    assert db.deleted == [credential]
    assert db.committed
