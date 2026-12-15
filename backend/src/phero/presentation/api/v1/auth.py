"""Auth endpoints (OpenAPI v0 stubs; real OTP/JWT wired in BE-03)."""

from __future__ import annotations

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends

from phero.presentation.api.v1._stubs import STUB_COMPANY_ID, STUB_SHOP_ID, STUB_USER_ID
from phero.presentation.deps import optional_bearer_token
from phero.presentation.schemas.auth import (
    LoginRequest,
    OtpRequest,
    OtpRequestResponse,
    OtpVerifyRequest,
    TokenResponse,
    UserProfile,
)
from phero.presentation.schemas.common import PROBLEM_RESPONSES, UserRole

router = APIRouter(tags=["auth"])


@router.post("/auth/otp/request", response_model=OtpRequestResponse, responses=PROBLEM_RESPONSES)
async def request_otp(body: OtpRequest) -> OtpRequestResponse:
    """Request a 6-digit login OTP for a shopkeeper phone number."""
    _ = body.phone
    return OtpRequestResponse(
        challenge_id=uuid4(),
        expires_in_s=300,
        simulated=True,
        simulated_code="482910",
    )


@router.post("/auth/otp/verify", response_model=TokenResponse, responses=PROBLEM_RESPONSES)
async def verify_otp(body: OtpVerifyRequest) -> TokenResponse:
    """Verify OTP and issue a shopkeeper JWT access token."""
    return TokenResponse(
        access_token="stub.jwt.shopkeeper",
        expires_in_s=3600,
        user=UserProfile(
            id=STUB_USER_ID,
            role=UserRole.SHOPKEEPER,
            display_name="Md. Jamal Uddin",
            phone=body.phone,
            shop_id=STUB_SHOP_ID,
        ),
    )


@router.post("/auth/login", response_model=TokenResponse, responses=PROBLEM_RESPONSES)
async def login(body: LoginRequest) -> TokenResponse:
    """Email and password login for brand/PRO and admin accounts."""
    is_admin = "admin" in body.email.lower()
    return TokenResponse(
        access_token="stub.jwt.admin" if is_admin else "stub.jwt.brand",
        expires_in_s=3600,
        user=UserProfile(
            id=STUB_USER_ID,
            role=UserRole.ADMIN if is_admin else UserRole.BRAND,
            display_name="Phero Admin" if is_admin else "Nadia Rahman",
            email=body.email,
            company_id=None if is_admin else STUB_COMPANY_ID,
        ),
    )


@router.get("/me", response_model=UserProfile, responses=PROBLEM_RESPONSES)
async def get_me(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> UserProfile:
    """Return the authenticated user's profile and tenant scope."""
    return UserProfile(
        id=STUB_USER_ID,
        role=UserRole.SHOPKEEPER,
        display_name="Md. Jamal Uddin",
        phone="01711001122",
        shop_id=STUB_SHOP_ID,
    )
