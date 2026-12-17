"""Ports for the EPR report: the PDF (BE-13, FR-EPR-04) and its summary text (AG-07)."""

from __future__ import annotations

from typing import Protocol

from phero.domain.services.epr_report import EprReportDocument


class EprReportPdfRenderer(Protocol):
    """Adapter interface for turning an EprReportDocument into PDF bytes."""

    def render(self, doc: EprReportDocument) -> bytes: ...


class ReportNarrator(Protocol):
    """Writes the summary paragraph. None means that the fixed template is used."""

    async def write(self, doc: EprReportDocument) -> str | None: ...
