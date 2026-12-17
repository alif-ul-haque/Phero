"""EPR compliance report PDF & CSV generation use case (BE-13, FR-EPR-04/05, AT-09)."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.application.ports.auth import Principal
from phero.application.ports.brand_queries import BrandQueryRepository
from phero.application.ports.reports import EprReportPdfRenderer, ReportNarrator
from phero.application.ports.uow import UnitOfWork
from phero.application.use_cases.brand_progress import GetBrandProgress, resolve_brand_company_id
from phero.domain.services.epr_progress import destination_for_pack_type
from phero.domain.services.epr_report import (
    EprReportDocument,
    EprReportLedgerRef,
    EprReportSku,
    EprReportThana,
    render_epr_report_csv,
)

_KG_QUANT = Decimal("0.001")
_GENESIS_HASH = "0" * 64


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class GeneratedReport:
    """Downloadable PDF or CSV report payload with cryptographic integrity headers."""

    content: bytes
    media_type: str
    filename: str
    sha256: str
    ledger_ok: bool
    ledger_latest_seq: int
    ledger_latest_hash: str


class GenerateEprReport:
    """Assemble strictly verified SQL figures + ledger refs into PDF or CSV reports."""

    def __init__(
        self,
        *,
        brand_query_repo: BrandQueryRepository,
        uow_factory: Callable[[], UnitOfWork],
        pdf_renderer: EprReportPdfRenderer,
        narrator: ReportNarrator | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._brand_query_repo = brand_query_repo
        self._uow_factory = uow_factory
        self._pdf_renderer = pdf_renderer
        self._narrator = narrator
        self._clock = clock
        self._progress_uc = GetBrandProgress(brand_query_repo=brand_query_repo, clock=clock)

    async def _build_document(self, company_id: UUID, *, year: int) -> EprReportDocument:
        progress = await self._progress_uc.execute_for_company(company_id, year=year)
        sku_rows = await self._brand_query_repo.list_sku_breakdown(company_id)
        ledger_ref_rows = await self._brand_query_repo.list_ledger_refs(company_id, limit=100)

        async with self._uow_factory() as uow:
            verification = await uow.ledger.verify()

        return EprReportDocument(
            company_id=progress.company_id,
            company_name=progress.company_name,
            epr_year=progress.epr_year,
            generated_at=progress.updated_at,
            categories=tuple(progress.categories),
            unattributed_kg=progress.unattributed_kg,
            thanas=tuple(
                EprReportThana(
                    thana=t.thana,
                    collected_kg=t.collected_kg,
                    dropoffs_count=t.dropoffs_count,
                )
                for t in progress.thanas
            ),
            skus=tuple(
                EprReportSku(
                    brand=s.brand,
                    name=s.name,
                    pack_type=s.pack_type,
                    epr_category=s.epr_category,
                    items=s.items,
                    kg=s.kg.quantize(_KG_QUANT, rounding=ROUND_HALF_UP),
                    destination_kind=destination_for_pack_type(s.pack_type),
                )
                for s in sku_rows
            ),
            ledger_ok=verification.ok,
            ledger_latest_seq=verification.latest_seq or 0,
            ledger_latest_hash=verification.latest_hash or _GENESIS_HASH,
            ledger_refs=tuple(
                EprReportLedgerRef(
                    seq=r.seq,
                    event_type=r.event_type,
                    dropoff_code=r.dropoff_code,
                    hash=r.hash,
                    created_at=r.created_at,
                )
                for r in ledger_ref_rows
            ),
        )

    async def generate_pdf(
        self,
        principal: Principal,
        *,
        year: int = 1,
        company_id: UUID | None = None,
    ) -> GeneratedReport:
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        doc = await self._build_document(resolved_company_id, year=year)
        if self._narrator is not None:
            doc = replace(doc, narrative=await self._narrator.write(doc))
        pdf_bytes = self._pdf_renderer.render(doc)
        return GeneratedReport(
            content=pdf_bytes,
            media_type="application/pdf",
            filename=f"phero-epr-year-{year}.pdf",
            sha256=hashlib.sha256(pdf_bytes).hexdigest(),
            ledger_ok=doc.ledger_ok,
            ledger_latest_seq=doc.ledger_latest_seq,
            ledger_latest_hash=doc.ledger_latest_hash,
        )

    async def generate_csv(
        self,
        principal: Principal,
        *,
        year: int = 1,
        company_id: UUID | None = None,
    ) -> GeneratedReport:
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        doc = await self._build_document(resolved_company_id, year=year)
        csv_bytes = render_epr_report_csv(doc).encode("utf-8")
        return GeneratedReport(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            filename=f"phero-epr-year-{year}.csv",
            sha256=hashlib.sha256(csv_bytes).hexdigest(),
            ledger_ok=doc.ledger_ok,
            ledger_latest_seq=doc.ledger_latest_seq,
            ledger_latest_hash=doc.ledger_latest_hash,
        )
