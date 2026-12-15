"""Authentication and current-user schemas (FR-AUTH)."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from phero.presentation.schemas.common import UserRole


class OtpRequest(BaseModel):
    phone: str = Field(min_length=10, max_length=20, examples=["01712344521"])


class OtpRequestResponse(BaseModel):
    challenge_id: UUID
    expires_in_s: int = Field(default=300, examples=[300])
    simulated: bool = Field(
        default=True,
        description="True when SMS_PROVIDER=console (on-screen demo OTP per FR-AUTH-05).",
    )
    simulated_code: str | None = Field(default=None, examples=["482910"])


class OtpVerifyRequest(BaseModel):
    phone: str = Field(min_length=10, max_length=20, examples=["01712344521"])
    code: str = Field(min_length=6, max_length=6, examples=["482910"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254, examples=["compliance@demo-pro.example"])
    password: str = Field(min_length=6, max_length=128)


class UserProfile(BaseModel):
    id: UUID
    role: UserRole
    display_name: str
    phone: str | None = None
    email: str | None = None
    shop_id: UUID | None = None
    company_id: UUID | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_s: int = Field(default=3600, examples=[3600])
    user: UserProfile
