"""Pure-Python fpdf2 adapter implementing EprReportPdfRenderer (BE-13, FR-EPR-04, AT-09)."""

from __future__ import annotations

from datetime import timedelta, timezone
from pathlib import Path

from fpdf import FPDF

from phero.domain.services.epr_report import EprReportDocument, build_deterministic_narrative

_DHAKA_TZ = timezone(timedelta(hours=6))

_DEFAULT_BANGLA_FONT_CANDIDATES: tuple[Path, ...] = (
    Path("C:/Windows/Fonts/Nirmala.ttf"),
    Path("C:/Windows/Fonts/NirmalaS.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansBengali-Regular.ttf"),
    Path("/usr/share/fonts/truetype/lohit-bengali/Lohit-Bengali.ttf"),
)


def _find_bangla_font(explicit_path: Path | None) -> Path | None:
    if explicit_path is not None and explicit_path.is_file():
        return explicit_path
    for candidate in _DEFAULT_BANGLA_FONT_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def _safe_text(text: str, *, unicode_ready: bool) -> str:
    if unicode_ready:
        return text
    ascii_ish = text.replace("\u2014", "-").replace("\u2013", "-")
    return ascii_ish.encode("latin-1", errors="replace").decode("latin-1")


class FpdfEprReportPdfRenderer:
    """Renders DoE 2026 EPR compliance reports to PDF bytes using fpdf2."""

    def __init__(self, *, font_path: Path | None = None) -> None:
        self._font_path = font_path

    def render(self, doc: EprReportDocument) -> bytes:
        pdf = FPDF(orientation="P", unit="mm", format="A4")
        pdf.set_auto_page_break(auto=True, margin=14)
        pdf.add_page()

        unicode_ready = False
        font_family = "Helvetica"
        resolved_font = _find_bangla_font(self._font_path)
        if resolved_font is not None:
            try:
                pdf.add_font("PheroUnicode", "", str(resolved_font))
                font_family = "PheroUnicode"
                unicode_ready = True
            except Exception:
                font_family = "Helvetica"
                unicode_ready = False

        def _set_font(size: int, *, bold: bool = False) -> None:
            style = "" if unicode_ready else ("B" if bold else "")
            pdf.set_font(font_family, style=style, size=size)

        def _t(value: str) -> str:
            return _safe_text(value, unicode_ready=unicode_ready)

        # 1. Cover Header & Ledger Integrity Stamp
        pdf.set_fill_color(15, 118, 110)
        pdf.set_text_color(255, 255, 255)
        _set_font(15, bold=True)
        title = (
            "ফেরো (Phero) — EPR Compliance Report"
            if unicode_ready
            else "Phero (Fero) - EPR Compliance Report"
        )
        pdf.cell(0, 11, _t(title), new_x="LMARGIN", new_y="NEXT", fill=True)

        pdf.set_text_color(20, 20, 20)
        pdf.ln(3)
        _set_font(10, bold=True)
        dhaka_time = doc.generated_at.astimezone(_DHAKA_TZ).strftime("%Y-%m-%d %H:%M +06:00")
        meta_line = (
            f"Company: {doc.company_name}  |  EPR Year: {doc.epr_year}  |  Generated: {dhaka_time}"
        )
        pdf.cell(0, 6, _t(meta_line), new_x="LMARGIN", new_y="NEXT")
        _set_font(9)
        ledger_badge = "VERIFIED" if doc.ledger_ok else "BROKEN"
        pdf.cell(
            0,
            5,
            _t(
                f"Ledger Chain: {ledger_badge}  |  Latest Seq: #{doc.ledger_latest_seq}  |  "
                f"Head Hash: {doc.ledger_latest_hash[:24]}..."
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(3)

        # Checked text of the language model, else the deterministic template (FR-EPR-05)
        narrative = doc.narrative or build_deterministic_narrative(doc)
        _set_font(9)
        pdf.multi_cell(0, 5, _t(narrative))
        pdf.ln(3)

        # 2. Five-Category EPR Obligation & Attainment Table
        _set_font(11, bold=True)
        pdf.cell(
            0,
            7,
            _t("1. EPR Category Progress (Approved & Paid Drop-offs Only)"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        headers = [
            ("Category", 28),
            ("Placed (kg)", 28),
            ("Collect %", 22),
            ("Recycle %", 22),
            ("Target (kg)", 30),
            ("Collected (kg)", 30),
            ("Progress %", 24),
        ]
        pdf.set_fill_color(230, 244, 241)
        _set_font(8, bold=True)
        for label, width in headers:
            pdf.cell(width, 6, _t(label), border=1, fill=True)
        pdf.ln()

        _set_font(8)
        for cat in doc.categories:
            pdf.cell(28, 6, _t(cat.category.value), border=1)
            pdf.cell(28, 6, f"{cat.placed_on_market_kg:.3f}", border=1, align="R")
            pdf.cell(22, 6, f"{cat.collect_target_pct:.2f}%", border=1, align="R")
            pdf.cell(22, 6, f"{cat.recycle_target_pct:.2f}%", border=1, align="R")
            pdf.cell(30, 6, f"{cat.target_kg:.3f}", border=1, align="R")
            pdf.cell(30, 6, f"{cat.collected_kg:.3f}", border=1, align="R")
            pdf.cell(24, 6, f"{cat.progress_pct:.1f}%", border=1, align="R")
            pdf.ln()

        pdf.ln(1)
        _set_font(8)
        pdf.cell(
            0,
            5,
            _t(
                f"Unattributed network plastic (reported separately, never assigned to a brand): "
                f"{doc.unattributed_kg:.3f} kg"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(3)

        # 3. Thana Geographic Breakdown
        _set_font(11, bold=True)
        pdf.cell(0, 7, _t("2. Thana Geographic Breakdown"), new_x="LMARGIN", new_y="NEXT")
        if not doc.thanas:
            _set_font(8)
            pdf.cell(0, 5, _t("No verified drop-offs recorded yet."), new_x="LMARGIN", new_y="NEXT")
        else:
            _set_font(8, bold=True)
            pdf.cell(70, 6, _t("Thana"), border=1, fill=True)
            pdf.cell(45, 6, _t("Collected (kg)"), border=1, fill=True)
            pdf.cell(35, 6, _t("Drop-offs"), border=1, fill=True)
            pdf.ln()
            _set_font(8)
            for row in doc.thanas:
                pdf.cell(70, 6, _t(row.thana), border=1)
                pdf.cell(45, 6, f"{row.collected_kg:.3f}", border=1, align="R")
                pdf.cell(35, 6, str(row.dropoffs_count), border=1, align="R")
                pdf.ln()
        pdf.ln(3)

        # 4. SKU & End-of-Life Destination Table
        _set_font(11, bold=True)
        pdf.cell(
            0,
            7,
            _t("3. SKU Attribution & End-of-Life Destination"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        if not doc.skus:
            _set_font(8)
            pdf.cell(0, 5, _t("No attributed SKUs recorded yet."), new_x="LMARGIN", new_y="NEXT")
        else:
            _set_font(8, bold=True)
            pdf.cell(24, 6, _t("Brand"), border=1, fill=True)
            pdf.cell(52, 6, _t("SKU"), border=1, fill=True)
            pdf.cell(26, 6, _t("Pack Type"), border=1, fill=True)
            pdf.cell(18, 6, _t("Items"), border=1, fill=True)
            pdf.cell(24, 6, _t("Weight (kg)"), border=1, fill=True)
            pdf.cell(40, 6, _t("Destination"), border=1, fill=True)
            pdf.ln()
            _set_font(8)
            for sku in doc.skus:
                pdf.cell(24, 6, _t(sku.brand[:14]), border=1)
                pdf.cell(52, 6, _t(sku.name[:28]), border=1)
                pdf.cell(26, 6, _t(sku.pack_type.value), border=1)
                pdf.cell(18, 6, str(sku.items), border=1, align="R")
                pdf.cell(24, 6, f"{sku.kg:.3f}", border=1, align="R")
                pdf.cell(40, 6, _t(sku.destination_kind.value), border=1)
                pdf.ln()
        pdf.ln(3)

        # 5. Ledger Reference Appendix
        _set_font(11, bold=True)
        pdf.cell(
            0,
            7,
            _t("4. Append-Only Ledger References (Latest Verified Entries)"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        if not doc.ledger_refs:
            _set_font(8)
            pdf.cell(
                0,
                5,
                _t("No company-scoped ledger entries recorded yet."),
                new_x="LMARGIN",
                new_y="NEXT",
            )
        else:
            _set_font(8, bold=True)
            pdf.cell(18, 6, _t("Seq"), border=1, fill=True)
            pdf.cell(38, 6, _t("Event"), border=1, fill=True)
            pdf.cell(26, 6, _t("Drop-off"), border=1, fill=True)
            pdf.cell(62, 6, _t("Hash (prefix)"), border=1, fill=True)
            pdf.cell(40, 6, _t("Recorded (+06)"), border=1, fill=True)
            pdf.ln()
            _set_font(8)
            for ref in doc.ledger_refs[:25]:
                ref_ts = ref.created_at.astimezone(_DHAKA_TZ).strftime("%Y-%m-%d %H:%M")
                pdf.cell(18, 6, str(ref.seq), border=1, align="R")
                pdf.cell(38, 6, _t(ref.event_type), border=1)
                pdf.cell(26, 6, _t(ref.dropoff_code), border=1)
                pdf.cell(62, 6, _t(f"{ref.hash[:28]}..."), border=1)
                pdf.cell(40, 6, _t(ref_ts), border=1)
                pdf.ln()

        return bytes(pdf.output())
