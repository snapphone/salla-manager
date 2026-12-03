import hashlib
import hmac

import pytest

from app.services.salla_webhook_security import verify_salla_signature


def test_valid_salla_hmac_signature() -> None:
    body = b'{"event":"app.store.authorize","merchant":123}'
    secret = "test-webhook-secret"
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_salla_signature(body, signature, secret)
    assert verify_salla_signature(body, "sha256=" + signature, secret)


def test_signature_rejects_tampered_body() -> None:
    secret = "test-webhook-secret"
    signature = hmac.new(secret.encode(), b"original", hashlib.sha256).hexdigest()
    assert not verify_salla_signature(b"tampered", signature, secret)


@pytest.mark.parametrize("signature", ["", "invalid", "g" * 64, "a" * 63, "a" * 65])
def test_signature_rejects_malformed_values(signature: str) -> None:
    assert not verify_salla_signature(b"body", signature, "test-webhook-secret")


def test_signature_rejects_empty_secret() -> None:
    assert not verify_salla_signature(b"body", "a" * 64, "")
