"""Analytics default-store selection must preserve managed API-key scope."""
import uuid
from types import SimpleNamespace

from app.api.v1.endpoints.analytics import _default_store_selection


class FakeScalars:
    def __init__(self, values):
        self.values = values
        self.statement = None

    def scalars(self, statement):
        self.statement = statement
        return self

    def all(self):
        return self.values


def test_platform_admin_api_key_defaults_only_to_its_explicit_store_scope():
    allowed_store = uuid.uuid4()
    db = FakeScalars([allowed_store])
    actor = SimpleNamespace(
        id=uuid.uuid4(),
        is_active=True,
        is_platform_admin=True,
        _api_key_store_ids={str(allowed_store)},
    )

    store_ids, scope = _default_store_selection(db, actor)

    assert store_ids == [allowed_store]
    assert scope == "api_key_stores"
    compiled = db.statement.compile()
    assert str(allowed_store) in str(compiled.params.values())


def test_empty_api_key_store_scope_never_falls_back_to_platform_admin():
    db = FakeScalars([])
    actor = SimpleNamespace(
        id=uuid.uuid4(),
        is_active=True,
        is_platform_admin=True,
        _api_key_store_ids=set(),
    )

    store_ids, scope = _default_store_selection(db, actor)

    assert store_ids == []
    assert scope == "api_key_stores"
    assert db.statement is None


def test_staff_user_without_api_key_keeps_assigned_store_scope():
    assigned_store = uuid.uuid4()
    db = FakeScalars([assigned_store])
    actor = SimpleNamespace(
        id=uuid.uuid4(),
        is_active=True,
        is_platform_admin=False,
    )

    store_ids, scope = _default_store_selection(db, actor)

    assert store_ids == [assigned_store]
    assert scope == "assigned_stores"
    assert db.statement is not None
