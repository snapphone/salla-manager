import pytest

from app.services.passwords import DUMMY_PASSWORD_HASH, hash_password, verify_password


def test_password_hash_round_trip() -> None:
    password = "Correct-Horse-Battery-42!"
    encoded = hash_password(password)

    assert encoded != password
    assert verify_password(password, encoded)
    assert not verify_password("wrong-password-value", encoded)


def test_password_hash_rejects_short_password() -> None:
    with pytest.raises(ValueError, match="at least 12"):
        hash_password("short")


def test_password_hash_rejects_oversized_password() -> None:
    with pytest.raises(ValueError, match="1024"):
        hash_password("x" * 1025)


def test_dummy_hash_is_not_a_valid_account_password() -> None:
    assert not verify_password("any-user-password", DUMMY_PASSWORD_HASH)


def test_malformed_hash_fails_closed() -> None:
    assert verify_password("some-password", "not-an-argon2-hash") is False
