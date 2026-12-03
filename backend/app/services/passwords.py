"""Password hashing helpers. pwdlib's recommended profile uses Argon2id."""
from pwdlib import PasswordHash

_password_hash = PasswordHash.recommended()
# Perform an Argon2 verification for unknown email addresses too, reducing
# account-enumeration timing differences.
DUMMY_PASSWORD_HASH = _password_hash.hash("not-a-real-account-password")


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")
    if len(password) > 1024:
        raise ValueError("Password must not exceed 1024 characters")
    return _password_hash.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    # A malformed or legacy hash must never turn a login attempt into a 500.
    try:
        return bool(_password_hash.verify(password, encoded_hash))
    except Exception:
        return False
