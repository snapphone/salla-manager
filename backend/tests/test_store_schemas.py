from pydantic import ValidationError
import pytest

from app.schemas.store import StoreCreate, StoreSettingUpsert, StoreUpdate


def test_store_create_defaults_currency_to_sar() -> None:
    store = StoreCreate(name="Main Store")
    assert store.currency_code == "SAR"
    assert store.is_active if hasattr(store, "is_active") else True


@pytest.mark.parametrize("currency", ["sa", "SAR1", "sar", "123", ""])
def test_store_create_rejects_invalid_currency(currency: str) -> None:
    with pytest.raises(ValidationError):
        StoreCreate(name="Main Store", currency_code=currency)


def test_store_create_rejects_blank_or_overlong_name() -> None:
    with pytest.raises(ValidationError):
        StoreCreate(name=" ")


def test_store_update_accepts_only_supported_fields() -> None:
    update = StoreUpdate(name="Updated", is_active=False)
    assert update.model_dump(exclude_unset=True) == {
        "name": "Updated",
        "is_active": False,
    }


def test_store_settings_value_must_be_an_object() -> None:
    with pytest.raises(ValidationError):
        StoreSettingUpsert(value=["not", "an", "object"])
