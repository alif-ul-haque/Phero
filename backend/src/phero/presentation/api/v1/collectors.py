"""Collector lookup and registration endpoints wired to BE-04 use cases (FR-SHOP-03/04)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from phero.application.ports.auth import Principal
from phero.application.ports.network import CollectorRecord
from phero.application.use_cases.network import RegisterCollectorInput
from phero.application.use_cases.passport import PickerPassportResult
from phero.container import Container
from phero.domain.values import RewardType as DomainRewardType
from phero.domain.values import UserRole
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.common import PROBLEM_RESPONSES, RewardType
from phero.presentation.schemas.shops import (
    CollectorCreateRequest,
    CollectorListResponse,
    CollectorResponse,
    PassportDailyItem,
    PassportShopItem,
    PickerPassportResponse,
    ShareablePickerPassportResponse,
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


def _map_passport(result: PickerPassportResult) -> PickerPassportResponse:
    return PickerPassportResponse(
        collector_id=result.collector_id,
        collector_code=result.collector_code,
        collector_name=result.collector_name,
        msisdn_masked=result.msisdn_masked,
        first_seen_at=result.first_seen_at,
        days=result.days,
        can_share=result.can_share,
        consent_at=result.consent_at,
        total_dropoffs=result.total_dropoffs,
        total_verified_kg=result.total_verified_kg,
        total_income_bdt=result.total_income_bdt,
        daily=[
            PassportDailyItem(
                day=row.day,
                dropoffs_count=row.dropoffs_count,
                verified_kg=row.verified_kg,
                income_bdt=row.income_bdt,
            )
            for row in result.daily
        ],
        shops_used=[
            PassportShopItem(
                shop_id=row.shop_id,
                shop_code=row.shop_code,
                shop_name=row.shop_name,
                thana=row.thana,
                dropoffs_count=row.dropoffs_count,
                verified_kg=row.verified_kg,
            )
            for row in result.shops_used
        ],
        generated_at=result.generated_at,
    )


@router.get(
    "/{collector_id}/passport",
    response_model=PickerPassportResponse,
    responses=PROBLEM_RESPONSES,
)
async def get_picker_passport(
    collector_id: UUID,
    _principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    days: Annotated[int, Query(description="Rolling window in days: 30 or 90")] = 30,
) -> PickerPassportResponse:
    """Return a collector's verified kg and income history (FR-PASS-01, UC-08)."""
    result = await container.get_picker_passport_use_case().execute(
        collector_id=collector_id,
        days=days,
    )
    return _map_passport(result)


@router.get(
    "/{collector_id}/passport/share",
    response_model=ShareablePickerPassportResponse,
    responses=PROBLEM_RESPONSES,
)
async def get_shareable_picker_passport(
    collector_id: UUID,
    _principal: Annotated[Principal, Depends(require_roles(UserRole.SHOPKEEPER, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    days: Annotated[int, Query(description="Rolling window in days: 30 or 90")] = 30,
) -> ShareablePickerPassportResponse:
    """Return a consent-gated shareable Picker Passport with ledger stamp (FR-PASS-02)."""
    result = await container.get_shareable_picker_passport_use_case().execute(
        collector_id=collector_id,
        days=days,
    )
    base = _map_passport(result.passport)
    return ShareablePickerPassportResponse(
        **base.model_dump(),
        ledger_ok=result.ledger_ok,
        latest_seq=result.latest_seq,
        latest_hash=result.latest_hash,
    )
