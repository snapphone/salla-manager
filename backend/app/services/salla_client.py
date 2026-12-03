"""Salla Merchant API client with automatic serialized token refresh."""
from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.salla_oauth import refresh_salla_connection


def salla_api_request(
    db: Session,
    *,
    connection_id: UUID,
    method: str,
    path: str,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
) -> Any:
    """Make an authenticated Merchant API request for one store connection.

    Paths are relative to the configured Merchant API base URL. The caller must
    authorize store access before calling this service.
    """
    normalized_path = path.strip().lstrip("/")
    if not normalized_path or "://" in normalized_path or ".." in normalized_path.split("/"):
        raise ValueError("Salla API path must be a safe relative path")

    access_token = refresh_salla_connection(db, connection_id=connection_id)
    url = f"{settings.salla_api_base_url.rstrip('/')}/{normalized_path}"
    try:
        response = httpx.request(
            method.upper(),
            url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            },
            params=params,
            json=json_body,
            timeout=httpx.Timeout(25.0, connect=5.0),
        )
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Unable to reach Salla Merchant API") from None

    if response.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail=f"Salla Merchant API request failed ({response.status_code})",
        )
    if not response.content:
        return None
    try:
        return response.json()
    except ValueError:
        raise HTTPException(status_code=502, detail="Salla Merchant API returned invalid JSON") from None
