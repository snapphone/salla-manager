"""Store API request and response schemas."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing import Annotated

CurrencyCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
StoreName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class StoreCreate(BaseModel):
    name: StoreName
    salla_store_id: str | None = Field(default=None, max_length=100)
    domain: str | None = Field(default=None, max_length=255)
    currency_code: CurrencyCode = "SAR"


class StoreUpdate(BaseModel):
    name: StoreName | None = None
    domain: str | None = Field(default=None, max_length=255)
    currency_code: CurrencyCode | None = None
    is_active: bool | None = None


class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    salla_store_id: str | None
    name: str
    domain: str | None
    currency_code: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StoreSettingUpsert(BaseModel):
    value: dict = Field(max_length=100)
