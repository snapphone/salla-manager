"""Salla Merchant API client with automatic serialized token refresh."""
from typing import Any
import time
from uuid import UUID

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import StoreConnection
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
    response = None
    for attempt in range(3):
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
            if attempt == 2:
                raise HTTPException(status_code=502, detail="Unable to reach Salla Merchant API") from None
            time.sleep(2 ** attempt)
            continue

        if response.status_code == 429 or 500 <= response.status_code < 600:
            if attempt < 2:
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after is not None else float(2 ** attempt)
                except ValueError:
                    delay = float(2 ** attempt)
                time.sleep(max(1.0, min(delay, 30.0)))
                continue
        break

    if response is None:
        raise HTTPException(status_code=502, detail="Unable to reach Salla Merchant API")
    if response.status_code == 401:
        connection = db.get(StoreConnection, connection_id)
        if connection is not None:
            connection.status = "reauthorization_required"
            db.commit()
        raise HTTPException(
            status_code=409,
            detail="Salla authorization is no longer valid; reauthorize this store",
        )
    if response.status_code == 403:
        raise HTTPException(
            status_code=403,
            detail="Salla app is missing permission for this resource",
        )
    if response.status_code == 429:
        raise HTTPException(
            status_code=503,
            detail="Salla Merchant API rate limit persisted after retries",
        )
    if response.status_code >= 500:
        raise HTTPException(
            status_code=502,
            detail=f"Salla Merchant API temporary failure ({response.status_code})",
        )
    if response.status_code >= 400:
        raise HTTPException(
            status_code=422,
            detail=f"Salla Merchant API rejected the request ({response.status_code})",
        )
    if not response.content:
        return None
    try:
        return response.json()
    except ValueError:
        raise HTTPException(status_code=502, detail="Salla Merchant API returned invalid JSON") from None
