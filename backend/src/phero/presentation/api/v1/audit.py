"""Public read-only auditor endpoints accessed via hashed share-link tokens (FR-LED-06)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter

from phero.presentation.api.v1._stubs import (
    STUB_HASH,
    STUB_NOW,
    sample_dropoff_detail,
    sample_dropoff_summary,
    sample_five_epr_categories,
)
from phero.presentation.schemas.brand import AuditOverviewResponse
from phero.presentation.schemas.common import PROBLEM_RESPONSES
from phero.presentation.schemas.dropoffs import DropoffDetailResponse

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/{token}", response_model=AuditOverviewResponse, responses=PROBLEM_RESPONSES)
async def get_audit_overview(token: str) -> AuditOverviewResponse:
    """Public read-only audit overview for an unexpired, unrevoked share link."""
    _ = token
    return AuditOverviewResponse(
        company_name="Dhaka Circular PRO (Demo)",
        epr_year=1,
        ledger_ok=True,
        latest_seq=24881,
        latest_hash=STUB_HASH,
        categories=sample_five_epr_categories(),
        batches=[sample_dropoff_summary()],
        generated_at=STUB_NOW,
    )


@router.get(
    "/{token}/dropoffs/{dropoff_id}",
    response_model=DropoffDetailResponse,
    responses=PROBLEM_RESPONSES,
)
async def get_audit_dropoff(token: str, dropoff_id: UUID) -> DropoffDetailResponse:
    """Public read-only batch evidence view for auditors (photos, GPS, checks, hashes)."""
    _ = token
    return sample_dropoff_detail(dropoff_id)
