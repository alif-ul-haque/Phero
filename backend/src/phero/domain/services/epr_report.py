"""Pure EPR compliance report model, deterministic narrative, and CSV builder (BE-13)."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from phero.domain.services.epr_progress import CategoryProgressMetrics
from phero.domain.values import DestinationKind, EprCategory, PackType

_KG_QUANT = Decimal("0.001")


@dataclass(frozen=True, slots=True)
class EprReportThana:
    """Thana-level verified collection summary row inside an EPR report."""

    thana: str
    collected_kg: Decimal
    dropoffs_count: int


@dataclass(frozen=True, slots=True)
class EprReportSku:
    """SKU-level attribution and end-of-life row inside an EPR report."""

    brand: str
    name: str
    pack_type: PackType
    epr_category: EprCategory
    items: int
    kg: Decimal
    destination_kind: DestinationKind


@dataclass(frozen=True, slots=True)
class EprReportLedgerRef:
    """Resolvable append-only ledger entry reference linked to a company's verified drop-off."""

    seq: int
    event_type: str
    dropoff_code: str
    hash: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class EprReportDocument:
    """Complete immutable EPR compliance report assembled strictly from verified SQL data."""

    company_id: UUID
    company_name: str
    epr_year: int
    generated_at: datetime
    categories: tuple[CategoryProgressMetrics, ...]
    unattributed_kg: Decimal
    thanas: tuple[EprReportThana, ...]
    skus: tuple[EprReportSku, ...]
    ledger_ok: bool
    ledger_latest_seq: int
    ledger_latest_hash: str
    ledger_refs: tuple[EprReportLedgerRef, ...]
    # Checked text of the language model; without it the template is printed (FR-EPR-05).
    narrative: str | None = None


def build_deterministic_narrative(doc: EprReportDocument) -> str:
    """Build a deterministic compliance summary without LLM involvement (FR-EPR-05)."""
    total_collected = sum(
        (cat.collected_kg for cat in doc.categories),
        Decimal("0.000"),
    ).quantize(_KG_QUANT, rounding=ROUND_HALF_UP)
    total_target = sum(
        (cat.target_kg for cat in doc.categories),
        Decimal("0.000"),
    ).quantize(_KG_QUANT, rounding=ROUND_HALF_UP)
    ledger_state = "VERIFIED" if doc.ledger_ok else "VERIFICATION_FAILED"
    return (
        f"[Deterministic template — FR-EPR-05] EPR Year {doc.epr_year} compliance report for "
        f"{doc.company_name} under Bangladesh Extended Producer Responsibility Guidelines for "
        f"Plastic Waste Management, 2026 (S.R.O. No. 293-Act/2026). Total verified attributed "
        f"collection across all five EPR categories is {total_collected} kg against an aggregate "
        f"collection target of {total_target} kg (unattributed network plastic: "
        f"{doc.unattributed_kg} kg, never assigned to any brand). All figures derive exclusively "
        f"from approved or paid drop-offs. Append-only ledger status: {ledger_state} through "
        f"sequence #{doc.ledger_latest_seq} (head hash {doc.ledger_latest_hash[:16]}...)."
    )


def render_epr_report_csv(doc: EprReportDocument) -> str:
    """Render an Excel-safe UTF-8 BOM CSV with all category figures and ledger references."""
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "epr_category",
            "placed_on_market_kg",
            "collect_target_pct",
            "recycle_target_pct",
            "target_kg",
            "collected_kg",
            "progress_pct",
            "unattributed_kg",
            "ledger_verified",
            "ledger_latest_seq",
            "ledger_latest_hash",
            "ledger_entry_seqs",
        ]
    )
    seqs = ";".join(str(ref.seq) for ref in doc.ledger_refs)
    for cat in doc.categories:
        writer.writerow(
            [
                cat.category.value,
                f"{cat.placed_on_market_kg:.3f}",
                f"{cat.collect_target_pct:.2f}",
                f"{cat.recycle_target_pct:.2f}",
                f"{cat.target_kg:.3f}",
                f"{cat.collected_kg:.3f}",
                f"{cat.progress_pct:.1f}",
                f"{doc.unattributed_kg:.3f}",
                "true" if doc.ledger_ok else "false",
                str(doc.ledger_latest_seq),
                doc.ledger_latest_hash,
                seqs,
            ]
        )
    return buf.getvalue()
