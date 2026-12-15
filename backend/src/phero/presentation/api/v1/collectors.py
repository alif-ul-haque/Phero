"""Collector lookup and registration endpoints (OpenAPI v0 stubs; wired in BE-04)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, status

from phero.presentation.api.v1._stubs import STUB_SHOP_ID, sample_collector
from phero.presentation.deps import optional_bearer_token
from phero.presentation.schemas.common import PROBLEM_RESPONSES
from phero.presentation.schemas.shops import (
    CollectorCreateRequest,
    CollectorListResponse,
    CollectorResponse,
)

router = APIRouter(prefix="/collectors", tags=["collectors"])


@router.get("", response_model=CollectorListResponse, responses=PROBLEM_RESPONSES)
async def find_collectors(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    phone: Annotated[
        str | None,
        Query(description="Search by phone ignoring spaces/dashes"),
    ] = None,
) -> CollectorListResponse:
    """Find registered collectors by phone number."""
    _ = phone
    return CollectorListResponse(items=[sample_collector()])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=CollectorResponse,
    responses=PROBLEM_RESPONSES,
)
async def register_collector(
    body: CollectorCreateRequest,
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> CollectorResponse:
    """Register a new collector at the shop during their first drop-off."""
    now = datetime.now(UTC)
    digits = "".join(ch for ch in body.payout_msisdn if ch.isdigit())
    masked = f"{digits[:5]}-••{digits[-4:]}" if len(digits) >= 9 else "01712-••4521"
    return CollectorResponse(
        id=uuid4(),
        code="P-0218",
        phone=body.phone,
        msisdn_masked=masked,
        name=body.name,
        payout_msisdn=body.payout_msisdn,
        reward_pref=body.reward_pref,
        registered_shop_id=STUB_SHOP_ID,
        daily_cap_kg=Decimal("15.000"),
        consent_at=now if body.consent_granted else None,
        created_at=now,
    )
