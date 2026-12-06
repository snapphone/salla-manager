"""Central store authorization lifecycle and assignment tests."""
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.authorization import has_permission, require_store_access


class ScalarSequence:
    """Small SQLAlchemy Session substitute returning queued scalar results."""

    def __init__(self, *values):
        self.values = iter(values)
        self.statements = []

    def scalar(self, statement):
        self.statements.append(statement)
        return next(self.values)


def user(*, active=True, platform_admin=False):
    return SimpleNamespace(
        id=uuid.uuid4(),
        is_active=active,
        is_platform_admin=platform_admin,
    )


def test_inactive_user_is_rejected_before_database_access():
    db = ScalarSequence()
    with pytest.raises(HTTPException) as exc:
        require_store_access(db, user=user(active=False), store_id=uuid.uuid4())
    assert exc.value.status_code == 403
    assert db.statements == []


@pytest.mark.parametrize("is_platform_admin", [False, True])
def test_missing_or_inactive_store_is_hidden_from_all_users(is_platform_admin):
    db = ScalarSequence(None)
    with pytest.raises(HTTPException) as exc:
        require_store_access(
            db,
            user=user(platform_admin=is_platform_admin),
            store_id=uuid.uuid4(),
        )
    assert exc.value.status_code == 404
    assert len(db.statements) == 1


def test_platform_admin_can_access_existing_active_store():
    db = ScalarSequence(True)
    require_store_access(
        db,
        user=user(platform_admin=True),
        store_id=uuid.uuid4(),
    )
    assert len(db.statements) == 1


def test_assigned_user_can_access_active_store():
    db = ScalarSequence(True, True)
    require_store_access(db, user=user(), store_id=uuid.uuid4())
    assert len(db.statements) == 2


def test_unassigned_user_receives_not_found_for_active_store():
    db = ScalarSequence(True, False)
    with pytest.raises(HTTPException) as exc:
        require_store_access(db, user=user(), store_id=uuid.uuid4())
    assert exc.value.status_code == 404
    assert len(db.statements) == 2


def test_assigned_user_can_manage_inactive_store_when_explicitly_allowed():
    db = ScalarSequence(False, True)
    require_store_access(
        db,
        user=user(),
        store_id=uuid.uuid4(),
        allow_inactive=True,
    )
    assert len(db.statements) == 2


def test_inactive_store_remains_hidden_without_explicit_lifecycle_override():
    db = ScalarSequence(False)
    with pytest.raises(HTTPException) as exc:
        require_store_access(db, user=user(platform_admin=True), store_id=uuid.uuid4())
    assert exc.value.status_code == 404



def test_api_key_store_restriction_rejects_unassigned_store_before_db_access():
    actor = user(platform_admin=True)
    actor._api_key_store_ids = {str(uuid.uuid4())}
    db = ScalarSequence()
    with pytest.raises(HTTPException) as exc:
        require_store_access(db, user=actor, store_id=uuid.uuid4())
    assert exc.value.status_code == 404
    assert db.statements == []


def test_api_key_store_restriction_allows_only_assigned_store():
    store_id = uuid.uuid4()
    actor = user(platform_admin=True)
    actor._api_key_store_ids = {str(store_id)}
    db = ScalarSequence(True)
    require_store_access(db, user=actor, store_id=store_id)
    assert len(db.statements) == 1


def test_api_key_scope_grants_only_explicit_permission():
    actor = user(platform_admin=True)
    actor._api_key_scopes = {"products.read"}
    assert has_permission(ScalarSequence(), user=actor, permission_key="products.read")
    assert not has_permission(ScalarSequence(), user=actor, permission_key="orders.read")
    assert not has_permission(ScalarSequence(), user=actor, permission_key="stores.manage")
