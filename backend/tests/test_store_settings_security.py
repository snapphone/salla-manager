from app.api.v1.endpoints.stores import _contains_sensitive_setting


def test_store_settings_reject_nested_secret_and_token_keys() -> None:
    assert _contains_sensitive_setting({"provider": {"refresh_token": "value"}})
    assert _contains_sensitive_setting({"credentials": {"clientSecret": "value"}})
    assert _contains_sensitive_setting({"salla_api_key": "value"})


def test_store_settings_allow_non_secret_configuration() -> None:
    assert not _contains_sensitive_setting({
        "fulfillment": {"enabled": True, "default_warehouse": "main"},
        "notifications": {"order_updates": True},
    })
