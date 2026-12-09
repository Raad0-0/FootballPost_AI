"""Pydantic v2 schemas for user authentication and responses.

Requires the `email-validator` package (install via `pip install pydantic[email]`
or `pip install email-validator`).
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    """Schema for user registration requests."""

    email: EmailStr
    password: str = Field(..., min_length=6)
    sportapi_key: str | None = None
    football_data_key: str | None = None
    api_sports_key: str | None = None
    gemini_api_key: str | None = None


class UserProfileUpdate(BaseModel):
    """Schema for updating user-level API keys and preferences."""

    sportapi_key: str | None = None
    football_data_key: str | None = None
    api_sports_key: str | None = None
    gemini_api_key: str | None = None


class UserLogin(BaseModel):
    """Schema for user login requests."""

    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """Schema for user data returned in API responses."""

    id: int
    email: str
    has_sportapi_key: bool = False
    has_football_data_key: bool = False
    has_api_sports_key: bool = False
    has_gemini_key: bool = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)



class TokenResponse(BaseModel):
    """Schema for JWT token responses."""

    access_token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    """Schema for simple message responses."""

    message: str
