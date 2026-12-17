"""Public read-only auditor endpoints accessed via hashed share-link tokens (BE-14, FR-LED-06)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from phero.container import Container
from phero.presentation.api.v1.dropoffs import map_dropoff_detail_response, map_dropoff_summary
from phero.presentation.deps import get_container
from phero.presentation.schemas.brand import AuditOverviewResponse, CategoryProgress
from phero.presentation.schemas.common import PROBLEM_RESPONSES, EprCategory
from phero.presentation.schemas.dropoffs import DropoffDetailResponse

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/{token}", response_model=AuditOverviewResponse, responses=PROBLEM_RESPONSES)
async def get_audit_overview(
    token: str,
    container: Annotated[Container, Depends(get_container)],
    year: Annotated[int, Query(ge=1, le=10)] = 1,
) -> AuditOverviewResponse:
    """Public read-only audit overview for an unexpired, unrevoked share link (UC-05)."""
    result = await container.get_audit_overview_use_case().execute(token=token, year=year)
    return AuditOverviewResponse(
        company_name=result.company_name,
        epr_year=result.epr_year,
        ledger_ok=result.ledger_ok,
        latest_seq=result.latest_seq,
        latest_hash=result.latest_hash,
        categories=[
            CategoryProgress(
                category=EprCategory(cat.category.value),
                placed_on_market_kg=cat.placed_on_market_kg,
                collect_target_pct=cat.collect_target_pct,
                recycle_target_pct=cat.recycle_target_pct,
                target_kg=cat.target_kg,
                collected_kg=cat.collected_kg,
                progress_pct=cat.progress_pct,
            )
            for cat in result.categories
        ],
        batches=[map_dropoff_summary(batch) for batch in result.batches],
        generated_at=result.generated_at,
    )


@router.get(
    "/{token}/dropoffs/{dropoff_id}",
    response_model=DropoffDetailResponse,
    responses=PROBLEM_RESPONSES,
)
async def get_audit_dropoff(
    token: str,
    dropoff_id: UUID,
    container: Annotated[Container, Depends(get_container)],
) -> DropoffDetailResponse:
    """Public read-only batch evidence view for auditors (photos, GPS, checks, hashes)."""
    result = await container.get_audit_dropoff_detail_use_case().execute(
        token=token,
        dropoff_id=dropoff_id,
    )
    return map_dropoff_detail_response(result)
