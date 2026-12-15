"""Brand EPR progress, reporting, and share-link endpoints (OpenAPI v0 stubs)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Response, status

from phero.presentation.api.v1._stubs import (
    STUB_COMPANY_ID,
    STUB_NOW,
    STUB_SHARE_LINK_ID,
    STUB_SHOP_ID,
    STUB_SKU_ID,
    sample_five_epr_categories,
)
from phero.presentation.deps import optional_bearer_token
from phero.presentation.schemas.brand import (
    BrandProgressResponse,
    BrandShopsResponse,
    BrandSkusResponse,
    BrandTrendResponse,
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
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    year: Annotated[int, Query(ge=1, le=10)] = 1,
) -> BrandProgressResponse:
    """Return collected kg against target for all five EPR categories (FR-EPR-01/02)."""
    return BrandProgressResponse(
        company_id=STUB_COMPANY_ID,
        company_name="Dhaka Circular PRO (Demo)",
        epr_year=year,
        categories=sample_five_epr_categories(),
        unattributed_kg=Decimal("114.300"),
        thanas=[
            ThanaBreakdownItem(thana="Mirpur", collected_kg=Decimal("820.400"), dropoffs_count=291),
            ThanaBreakdownItem(thana="Uttara", collected_kg=Decimal("575.300"), dropoffs_count=204),
        ],
        updated_at=STUB_NOW,
    )


@router.get("/trend", response_model=BrandTrendResponse, responses=PROBLEM_RESPONSES)
async def get_brand_trend(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    months: Annotated[int, Query(ge=1, le=24)] = 6,
) -> BrandTrendResponse:
    """Return monthly verified collection totals for the brand's company."""
    _ = months
    return BrandTrendResponse(
        months=[
            MonthlyTrendPoint(month="2026-10", collected_kg=Decimal("310.200"), dropoffs_count=112),
            MonthlyTrendPoint(month="2026-11", collected_kg=Decimal("490.500"), dropoffs_count=174),
            MonthlyTrendPoint(month="2026-12", collected_kg=Decimal("595.000"), dropoffs_count=209),
        ],
    )


@router.get("/shops", response_model=BrandShopsResponse, responses=PROBLEM_RESPONSES)
async def get_brand_shops(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> BrandShopsResponse:
    """Return partner shop locations and collected kg for the brand map."""
    return BrandShopsResponse(
        items=[
            PartnerShopPoint(
                id=STUB_SHOP_ID,
                code="S-014",
                name="Jamal Store",
                thana="Mirpur",
                lat=23.8069,
                lng=90.3687,
                collected_kg=Decimal("184.500"),
                dropoffs_count=68,
            ),
        ],
    )


@router.get("/skus", response_model=BrandSkusResponse, responses=PROBLEM_RESPONSES)
async def get_brand_skus(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
) -> BrandSkusResponse:
    """Return SKU-level attribution and end-of-life destination breakdown."""
    return BrandSkusResponse(
        items=[
            SkuBreakdownItem(
                sku_id=STUB_SKU_ID,
                brand="sunsilk",
                name="Sunsilk Black Shine 6ml Sachet",
                pack_type=PackType.MULTILAYER,
                epr_category=EprCategory.FLEXIBLE,
                items=4120,
                kg=Decimal("94.760"),
                destination_kind=DestinationKind.ENERGY_RECOVERY,
            ),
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
