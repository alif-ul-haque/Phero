"""Collector lookup and registration endpoints wired to BE-04 use cases (FR-SHOP-03/04)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from phero.application.ports.auth import Principal
from phero.application.ports.network import CollectorRecord
from phero.application.use_cases.network import RegisterCollectorInput
from phero.container import Container
from phero.domain.values import RewardType as DomainRewardType
from phero.domain.values import UserRole
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.common import PROBLEM_RESPONSES, RewardType
from phero.presentation.schemas.shops import (
    CollectorCreateRequest,
    CollectorListResponse,
    CollectorResponse,
)

router = APIRouter(prefix="/collectors", tags=["collectors"])


def _map_collector(record: CollectorRecord) -> CollectorResponse:
    return CollectorResponse(
        id=record.id,
        code=record.code,
        phone=record.phone.local,
        msisdn_masked=record.payout_msisdn.masked,
        name=record.name,
        payout_msisdn=record.payout_msisdn.local,
        reward_pref=RewardType(record.reward_pref.value),
        registered_shop_id=record.registered_shop_id,
        daily_cap_kg=record.daily_cap_kg.value,
        consent_at=record.consent_at,
        created_at=record.created_at,
    )


@router.get("", response_model=CollectorListResponse, responses=PROBLEM_RESPONSES)
async def find_collectors(
    _principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    phone: Annotated[
        str | None,
        Query(description="Search by phone ignoring spaces/dashes"),
    ] = None,
) -> CollectorListResponse:
    """Find registered collectors by phone number ignoring dashes and spaces (FR-SHOP-04)."""
    records = await container.find_collectors_use_case().execute(raw_phone=phone)
    return CollectorListResponse(items=[_map_collector(rec) for rec in records])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=CollectorResponse,
    responses=PROBLEM_RESPONSES,
)
async def register_collector(
    body: CollectorCreateRequest,
    principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER))],
    container: Annotated[Container, Depends(get_container)],
) -> CollectorResponse:
    """Register a new collector at an approved partner shop with consent (FR-SHOP-03)."""
    record = await container.register_collector_use_case().execute(
        principal=principal,
        data=RegisterCollectorInput(
            phone=body.phone,
            name=body.name,
            payout_msisdn=body.payout_msisdn,
            reward_pref=DomainRewardType(body.reward_pref.value),
            consent_granted=body.consent_granted,
        ),
    )
    return _map_collector(record)
