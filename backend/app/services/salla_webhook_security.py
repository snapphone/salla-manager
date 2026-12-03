"""Salla webhook signature verification (HMAC-SHA256 over raw request bytes)."""
import hashlib
import hmac
import re


def verify_salla_signature(raw_body: bytes, supplied_signature: str, secret: str) -> bool:
    if not supplied_signature or not secret:
        return False
    signature = supplied_signature.strip()
    if signature.lower().startswith("sha256="):
        signature = signature[7:]
    if re.fullmatch(r"[0-9a-fA-F]{64}", signature) is None:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.lower())
