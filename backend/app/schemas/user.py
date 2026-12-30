"""Pydantic schemas for User entity."""
import re
from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.models.user import UserRole

EMAIL_REGEX = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"


class UserBase(BaseModel):
    """Base user properties."""

    email: str = Field(
        ...,
        max_length=255,
        description="Unique user email address",
    )
    role: UserRole = UserRole.APPLICANT

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        """Validate and normalize email string without third-party dependencies."""
        normalized = v.strip().lower()
        if not re.match(EMAIL_REGEX, normalized):
            raise ValueError("Invalid email address format")
        return normalized


class UserCreate(UserBase):
    """Schema for user registration / creation.

    Password is required on creation, but password_hash is never exposed in response models.
    """

    password: str = Field(
        ...,
        min_length=8,
        max_length=72,
        description="Plaintext password provided during registration (never stored plaintext)",
    )

    @field_validator("password")
    @classmethod
    def validate_password_byte_length(cls, v: str) -> str:
        """Reject passwords exceeding bcrypt's 72-byte UTF-8 input limit."""
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes.")
        return v


class UserUpdate(BaseModel):
    """Schema for updating user details."""

    email: Optional[str] = Field(None, max_length=255)
    is_active: Optional[bool] = None
    role: Optional[UserRole] = None
    password: Optional[str] = Field(None, min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def validate_password_byte_length(cls, v: Optional[str]) -> Optional[str]:
        """Reject passwords exceeding bcrypt's 72-byte UTF-8 input limit."""
        if v is not None and len(v.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes.")
        return v

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: Optional[str]) -> Optional[str]:
        """Validate email format if provided."""
        if v is None:
            return None
        normalized = v.strip().lower()
        if not re.match(EMAIL_REGEX, normalized):
            raise ValueError("Invalid email address format")
        return normalized


class UserSummary(BaseModel):
    """Minimal user summary representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: UserRole


class UserResponse(UserBase):
    """Full user response schema. Strictly excludes password / password_hash."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime
