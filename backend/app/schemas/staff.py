"""Validated request and response models for staff administration."""
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing import Annotated

Password = Annotated[str, StringConstraints(min_length=12, max_length=1024)]


class StaffCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    password: Password
    is_active: bool = True


class StaffUpdate(BaseModel):
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)] | None = None
    is_active: bool | None = None


class StaffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    is_active: bool
    is_platform_admin: bool


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    is_system: bool


class RoleAssignment(BaseModel):
    role_id: UUID


class StoreAssignment(BaseModel):
    store_id: UUID


class StaffPasswordReset(BaseModel):
    password: Password


class RolePermissionsUpdate(BaseModel):
    permission_ids: list[UUID] = Field(max_length=200)


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80, pattern=r".*\S.*")
    description: str | None = Field(default=None, max_length=2000)


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80, pattern=r".*\S.*")
    description: str | None = Field(default=None, max_length=2000)


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    key: str
    description: str | None
