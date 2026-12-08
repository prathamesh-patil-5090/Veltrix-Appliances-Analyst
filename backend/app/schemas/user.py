from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UserRole


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    default_role: UserRole = UserRole.STAFF
    is_superuser: bool = False


class RoleUpdate(BaseModel):
    default_role: UserRole


class UserUpdate(BaseModel):
    """Partial update. Omit a field to leave it unchanged."""

    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    default_role: UserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdate(BaseModel):
    """Self-service name/email update for the signed-in user."""

    full_name: str = Field(min_length=1, max_length=255)
    email: EmailStr


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    default_role: UserRole
    is_active: bool
    is_superuser: bool
    created_at: datetime


class UserListPage(BaseModel):
    items: list[UserPublic]
    total: int
    page: int
    page_size: int
