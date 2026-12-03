from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.services.salla_oauth import _expiry_from_payload


def test_salla_expiry_uses_absolute_unix_timestamp() -> None:
    now = datetime(2026, 12, 3, tzinfo=timezone.utc)
    expiry = _expiry_from_payload({"expires": 1796328000}, now)
    assert expiry.timestamp() == 1796328000


def test_salla_expiry_supports_expires_in_fallback() -> None:
    now = datetime(2026, 12, 3, tzinfo=timezone.utc)
    expiry = _expiry_from_payload({"expires_in": 3600}, now)
    assert expiry == datetime.fromtimestamp(now.timestamp() + 3600, tz=timezone.utc)


@pytest.mark.parametrize("payload", [{}, {"expires": "tomorrow"}, {"expires_in": 0}])
def test_salla_expiry_rejects_missing_or_invalid_values(payload: dict) -> None:
    with pytest.raises(HTTPException):
        _expiry_from_payload(payload, datetime.now(timezone.utc))
