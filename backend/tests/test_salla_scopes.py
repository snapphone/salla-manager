from app.services.salla_scopes import effective_salla_scopes, has_salla_scope


def test_read_write_grant_implies_read_only():
    granted = ["marketing.read_write", "specialoffers.read_write"]
    assert has_salla_scope(granted, "marketing.read")
    assert has_salla_scope(granted, "specialoffers.read")


def test_read_grant_does_not_imply_write():
    granted = ["marketing.read"]
    assert has_salla_scope(granted, "marketing.read")
    assert not has_salla_scope(granted, "marketing.read_write")


def test_missing_scope_is_denied():
    assert not has_salla_scope(["products.read_write"], "marketing.read")
    assert not has_salla_scope(None, "marketing.read")


def test_effective_scopes_preserve_original_grants():
    granted = ["customers.read_write", "offline_access"]
    effective = effective_salla_scopes(granted)
    assert effective == {"customers.read_write", "customers.read", "offline_access"}
    assert granted == ["customers.read_write", "offline_access"]
