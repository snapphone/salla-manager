"""Authenticated encryption for per-store OAuth credentials.

Set OAUTH_ENCRYPTION_KEY to a URL-safe base64 encoding of exactly 32 random
bytes. Keep it outside source control and the database. Rotations should use
a new key version and an explicit re-encryption procedure.
"""
import base64
import binascii
import uuid

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings


NONCE_BYTES = 12
KEY_BYTES = 32
AAD_PREFIX = b"salla-manager:oauth"


def _key() -> bytes:
    configured = settings.oauth_encryption_key
    if configured is None:
        raise RuntimeError("OAUTH_ENCRYPTION_KEY is not configured")
    try:
        key = base64.urlsafe_b64decode(configured.get_secret_value().encode("ascii"))
    except (ValueError, UnicodeError, binascii.Error) as exc:
        raise RuntimeError("OAUTH_ENCRYPTION_KEY must be URL-safe base64") from exc
    if len(key) != KEY_BYTES:
        raise RuntimeError("OAUTH_ENCRYPTION_KEY must decode to exactly 32 bytes")
    return key


def _aad(connection_id: uuid.UUID, token_type: str, key_version: int) -> bytes:
    if token_type not in {"access", "refresh"}:
        raise ValueError("token_type must be 'access' or 'refresh'")
    return b":".join(
        (AAD_PREFIX, str(connection_id).encode(), token_type.encode(), str(key_version).encode())
    )


def encrypt_token(
    plaintext: str,
    *,
    connection_id: uuid.UUID,
    token_type: str,
    key_version: int = 1,
) -> bytes:
    if not plaintext:
        raise ValueError("OAuth token cannot be empty")
    nonce = __import__("os").urandom(NONCE_BYTES)
    ciphertext = AESGCM(_key()).encrypt(
        nonce,
        plaintext.encode("utf-8"),
        _aad(connection_id, token_type, key_version),
    )
    return nonce + ciphertext


def decrypt_token(
    encrypted: bytes,
    *,
    connection_id: uuid.UUID,
    token_type: str,
    key_version: int = 1,
) -> str:
    if len(encrypted) <= NONCE_BYTES:
        raise ValueError("Encrypted OAuth token payload is invalid")
    nonce, ciphertext = encrypted[:NONCE_BYTES], encrypted[NONCE_BYTES:]
    plaintext = AESGCM(_key()).decrypt(
        nonce,
        ciphertext,
        _aad(connection_id, token_type, key_version),
    )
    return plaintext.decode("utf-8")
