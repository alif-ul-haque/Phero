"""Brand EPR progress (BE-12), reporting (BE-13), and share-link (BE-14) endpoints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Response, status

from phero.application.ports.auth import Principal
from phero.container import Container
from phero.domain.values import UserRole
from phero.presentation.api.v1._stubs import (
    STUB_COMPANY_ID,
    STUB_NOW,
    STUB_SHARE_LINK_ID,
)
from phero.presentation.deps import get_container, optional_bearer_token, require_roles
from phero.presentation.schemas.brand import (
    BrandProgressResponse,
    BrandShopsResponse,
    BrandSkusResponse,
    BrandTrendResponse,
    CategoryProgress,
    MonthlyTrendPoint,
    PartnerShopPoint,
    ShareLinkCreateRequest,
    ShareLinkListResponse,
    ShareLinkResponse,
    SkuBreakdownItem,
    ThanaBreakdownItem,
)
from phero.presentation.schemas.common import (
    PROBLEM_RESPONSES,
    DestinationKind,
    EprCategory,
    PackType,
)

router = APIRouter(prefix="/brand", tags=["brand"])


@router.get("/progress", response_model=BrandProgressResponse, responses=PROBLEM_RESPONSES)
async def get_brand_progress(
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    year: Annotated[int, Query(ge=1, le=10)] = 1,
    company_id: Annotated[UUID | None, Query()] = None,
) -> BrandProgressResponse:
    """Return collected kg against target for all five EPR categories (FR-EPR-01/02/03)."""
    result = await container.get_brand_progress_use_case().execute(
        principal,
        year=year,
        company_id=company_id,
    )
    return BrandProgressResponse(
        company_id=result.company_id,
        company_name=result.company_name,
        epr_year=result.epr_year,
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
        unattributed_kg=result.unattributed_kg,
        thanas=[
            ThanaBreakdownItem(
                thana=row.thana,
                collected_kg=row.collected_kg,
                dropoffs_count=row.dropoffs_count,
            )
            for row in result.thanas
        ],
        updated_at=result.updated_at,
    )


@router.get("/trend", response_model=BrandTrendResponse, responses=PROBLEM_RESPONSES)
async def get_brand_trend(
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    months: Annotated[int, Query(ge=1, le=24)] = 6,
    company_id: Annotated[UUID | None, Query()] = None,
) -> BrandTrendResponse:
    """Return monthly verified collection totals for the brand's company."""
    rows = await container.get_brand_trend_use_case().execute(
        principal,
        months=months,
        company_id=company_id,
    )
    return BrandTrendResponse(
        months=[
            MonthlyTrendPoint(
                month=row.month,
                collected_kg=row.collected_kg,
                dropoffs_count=row.dropoffs_count,
            )
            for row in rows
        ],
    )


@router.get("/shops", response_model=BrandShopsResponse, responses=PROBLEM_RESPONSES)
async def get_brand_shops(
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    company_id: Annotated[UUID | None, Query()] = None,
) -> BrandShopsResponse:
    """Return partner shop locations and verified kg for the brand map."""
    rows = await container.get_brand_shops_use_case().execute(
        principal,
        company_id=company_id,
    )
    return BrandShopsResponse(
        items=[
            PartnerShopPoint(
                id=row.id,
                code=row.code,
                name=row.name,
                thana=row.thana,
                lat=row.lat,
                lng=row.lng,
                collected_kg=row.collected_kg,
                dropoffs_count=row.dropoffs_count,
            )
            for row in rows
        ],
    )


@router.get("/skus", response_model=BrandSkusResponse, responses=PROBLEM_RESPONSES)
async def get_brand_skus(
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    company_id: Annotated[UUID | None, Query()] = None,
) -> BrandSkusResponse:
    """Return SKU-level attribution and end-of-life destination breakdown."""
    rows = await container.get_brand_skus_use_case().execute(
        principal,
        company_id=company_id,
    )
    return BrandSkusResponse(
        items=[
            SkuBreakdownItem(
                sku_id=row.sku_id,
                brand=row.brand,
                name=row.name,
                pack_type=PackType(row.pack_type.value),
                epr_category=EprCategory(row.epr_category.value),
                items=row.items,
                kg=row.kg,
                destination_kind=DestinationKind(row.destination_kind.value),
            )
            for row in rows
        ],
    )


@router.get(
    "/report.pdf",
    responses={
        200: {
            "description": "EPR compliance report PDF (WeasyPrint wired in BE-13)",
            "content": {"application/pdf": {}},
        },
        **PROBLEM_RESPONSES,
    },
)
async def download_report_pdf(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    year: Annotated[int, Query(ge=1, le=10)] = 1,
) -> Response:
    """Download the brand's EPR compliance report in PDF format."""
    stub_pdf = b"%PDF-1.4\n% Phero EPR Report stub\n%%EOF\n"
    return Response(
        content=stub_pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="phero-epr-year-{year}.pdf"'},
    )


@router.get(
    "/report.csv",
    responses={
        200: {
            "description": "EPR compliance report CSV with ledger references",
            "content": {"text/csv": {}},
        },
        **PROBLEM_RESPONSES,
    },
)
async def download_report_csv(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    year: Annotated[int, Query(ge=1, le=10)] = 1,
) -> Response:
    """Download the brand's EPR compliance report in CSV format."""
    csv_body = (
        "epr_category,placed_on_market_kg,target_kg,collected_kg,ledger_latest_seq\n"
        "flexible,20000.000,3000.000,945.200,24881\n"
    )
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="phero-epr-year-{year}.csv"'},
    )


@router.get("/share-links", response_model=ShareLinkListResponse, responses=PROBLEM_RESPONSES)
async def list_share_links(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> ShareLinkListResponse:
    """List active and revoked auditor share links for the brand's company."""
    return ShareLinkListResponse(
        items=[
            ShareLinkResponse(
                id=STUB_SHARE_LINK_ID,
                company_id=STUB_COMPANY_ID,
                token=None,
                audit_path=None,
                expires_at=STUB_NOW + timedelta(days=14),
                created_at=STUB_NOW,
                revoked_at=None,
            ),
        ],
    )


@router.post(
    "/share-links",
    status_code=status.HTTP_201_CREATED,
    response_model=ShareLinkResponse,
    responses=PROBLEM_RESPONSES,
)
async def create_share_link(
    body: ShareLinkCreateRequest,
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> ShareLinkResponse:
    """Create a time-limited read-only audit share link (expiry <= 30 days)."""
    now = datetime.now(UTC)
    token = "demo-audit-token"
    return ShareLinkResponse(
        id=uuid4(),
        company_id=STUB_COMPANY_ID,
        token=token,
        audit_path=f"/verify/{token}",
        expires_at=now + timedelta(days=body.expires_in_days),
        created_at=now,
        revoked_at=None,
    )


@router.delete(
    "/share-links/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=PROBLEM_RESPONSES,
)
async def revoke_share_link(
    link_id: UUID,
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> Response:
    """Revoke an existing auditor share link immediately."""
    _ = link_id
    return Response(status_code=status.HTTP_204_NO_CONTENT)
