"""Brand EPR progress (BE-12), reporting (BE-13), and share-link (BE-14) endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from phero.application.ports.auth import Principal
from phero.container import Container
from phero.domain.values import UserRole
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.brand import (
    AskCitation,
    AskFact,
    AskGuard,
    AskRequest,
    AskResponse,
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
            "description": "EPR compliance report PDF with ledger references (FR-EPR-04, AT-09)",
            "content": {"application/pdf": {}},
        },
        **PROBLEM_RESPONSES,
    },
)
async def download_report_pdf(
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    year: Annotated[int, Query(ge=1, le=10)] = 1,
    company_id: Annotated[UUID | None, Query()] = None,
) -> Response:
    """Download the brand's verified EPR compliance report in PDF format."""
    report = await container.generate_epr_report_use_case().generate_pdf(
        principal,
        year=year,
        company_id=company_id,
    )
    return Response(
        content=report.content,
        media_type=report.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{report.filename}"',
            "X-Report-SHA256": report.sha256,
            "X-Ledger-Latest-Seq": str(report.ledger_latest_seq),
            "X-Ledger-Latest-Hash": report.ledger_latest_hash,
        },
    )


@router.get(
    "/report.csv",
    responses={
        200: {
            "description": "EPR compliance report CSV with ledger references (FR-EPR-04, AT-09)",
            "content": {"text/csv": {}},
        },
        **PROBLEM_RESPONSES,
    },
)
async def download_report_csv(
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    year: Annotated[int, Query(ge=1, le=10)] = 1,
    company_id: Annotated[UUID | None, Query()] = None,
) -> Response:
    """Download the brand's verified EPR compliance report in CSV format."""
    report = await container.generate_epr_report_use_case().generate_csv(
        principal,
        year=year,
        company_id=company_id,
    )
    return Response(
        content=report.content,
        media_type=report.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{report.filename}"',
            "X-Report-SHA256": report.sha256,
            "X-Ledger-Latest-Seq": str(report.ledger_latest_seq),
            "X-Ledger-Latest-Hash": report.ledger_latest_hash,
        },
    )


@router.post("/ask", response_model=AskResponse, responses=PROBLEM_RESPONSES)
async def ask_epr_assistant(
    body: AskRequest,
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    company_id: Annotated[UUID | None, Query()] = None,
) -> AskResponse:
    """Answer a question about the EPR guideline or the brand's own progress (FR-QA-01..05)."""
    answer = await container.ask_epr_assistant_use_case().execute(
        principal,
        question=body.question,
        lang=body.lang,
        company_id=company_id,
    )
    return AskResponse(
        answer=answer.text,
        citations=[
            AskCitation(ref=c.ref, heading=c.heading, excerpt=c.text, source=c.source)
            for c in answer.citations
        ],
        facts=[AskFact(name=f.name, value=f.value, unit=f.unit) for f in answer.facts],
        guard=AskGuard(
            numbers_ok=answer.numbers_ok,
            citations_ok=answer.citations_ok,
            attempts=answer.attempts,
            fallback=answer.fallback,
        ),
        refused=answer.refused,
    )


@router.get("/share-links", response_model=ShareLinkListResponse, responses=PROBLEM_RESPONSES)
async def list_share_links(
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    company_id: Annotated[UUID | None, Query()] = None,
) -> ShareLinkListResponse:
    """List active and revoked auditor share links for the brand's company (FR-LED-06)."""
    links = await container.list_share_links_use_case().execute(
        principal,
        company_id=company_id,
    )
    return ShareLinkListResponse(
        items=[
            ShareLinkResponse(
                id=link.id,
                company_id=link.company_id,
                token=None,
                audit_path=None,
                expires_at=link.expires_at,
                created_at=link.created_at,
                revoked_at=link.revoked_at,
            )
            for link in links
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
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    company_id: Annotated[UUID | None, Query()] = None,
) -> ShareLinkResponse:
    """Create a time-limited read-only audit share link (expiry <= 30 days, FR-LED-06)."""
    created = await container.create_share_link_use_case().execute(
        principal,
        expires_in_days=body.expires_in_days,
        company_id=company_id,
    )
    return ShareLinkResponse(
        id=created.link.id,
        company_id=created.link.company_id,
        token=created.token,
        audit_path=created.audit_path,
        expires_at=created.link.expires_at,
        created_at=created.link.created_at,
        revoked_at=created.link.revoked_at,
    )


@router.delete(
    "/share-links/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=PROBLEM_RESPONSES,
)
async def revoke_share_link(
    link_id: UUID,
    principal: Annotated[Principal, Depends(require_roles(UserRole.BRAND, UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    company_id: Annotated[UUID | None, Query()] = None,
) -> Response:
    """Revoke an existing auditor share link immediately (FR-LED-06)."""
    await container.revoke_share_link_use_case().execute(
        principal,
        link_id=link_id,
        company_id=company_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
