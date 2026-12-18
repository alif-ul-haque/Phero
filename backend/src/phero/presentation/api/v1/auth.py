"""Auth endpoints wired to OTP, Argon2 password login, JWT, and /me use cases (BE-03)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from phero.application.ports.auth import Principal
from phero.application.use_cases.auth import UserProfileView
from phero.container import Container
from phero.presentation.deps import get_container, get_current_principal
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


def _map_profile(view: UserProfileView) -> UserProfile:
    return UserProfile(
        id=view.id,
        role=UserRole(view.role.value),
        display_name=view.display_name,
        phone=view.phone,
        email=view.email,
        shop_id=view.shop_id,
        company_id=view.company_id,
    )


@router.post("/auth/otp/request", response_model=OtpRequestResponse, responses=PROBLEM_RESPONSES)
async def request_otp(
    body: OtpRequest,
    container: Annotated[Container, Depends(get_container)],
) -> OtpRequestResponse:
    """Request a 6-digit login OTP for a shopkeeper phone number (FR-AUTH-01/05)."""
    issued = await container.request_otp_use_case().execute(body.phone)
    return OtpRequestResponse(
        challenge_id=issued.challenge_id,
        expires_in_s=issued.expires_in_s,
        simulated=issued.simulated,
        simulated_code=issued.simulated_code,
    )


@router.post("/auth/otp/verify", response_model=TokenResponse, responses=PROBLEM_RESPONSES)
async def verify_otp(
    body: OtpVerifyRequest,
    container: Annotated[Container, Depends(get_container)],
) -> TokenResponse:
    """Verify 6-digit OTP and issue a shopkeeper JWT access token (FR-AUTH-01/03)."""
    session = await container.verify_otp_use_case().execute(body.phone, body.code)
    return TokenResponse(
        access_token=session.access_token,
        expires_in_s=session.expires_in_s,
        user=_map_profile(session.user),
    )


@router.post("/auth/login", response_model=TokenResponse, responses=PROBLEM_RESPONSES)
async def login(
    request: Request,
    body: LoginRequest,
    container: Annotated[Container, Depends(get_container)],
) -> TokenResponse:
    """Email and Argon2 password login for brand/PRO and admin accounts (FR-AUTH-02/03)."""
    # Nginx puts the address of the visitor in X-Real-IP. Without Nginx we see the visitor itself.
    client = request.client.host if request.client else "unknown"
    container.login_limiter.use(request.headers.get("X-Real-IP", client))
    session = await container.login_use_case().execute(body.email, body.password)
    return TokenResponse(
        access_token=session.access_token,
        expires_in_s=session.expires_in_s,
        user=_map_profile(session.user),
    )


@router.get("/me", response_model=UserProfile, responses=PROBLEM_RESPONSES)
async def get_me(
    principal: Annotated[Principal, Depends(get_current_principal)],
    container: Annotated[Container, Depends(get_container)],
) -> UserProfile:
    """Return the authenticated user's profile and tenant scope (FR-AUTH-03/04)."""
    profile = await container.get_profile_use_case().execute(principal)
    return _map_profile(profile)
