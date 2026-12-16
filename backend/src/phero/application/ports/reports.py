"""Port for rendering EPR compliance reports to PDF bytes (BE-13, FR-EPR-04)."""

from __future__ import annotations

from typing import Protocol

from phero.domain.services.epr_report import EprReportDocument


class EprReportPdfRenderer(Protocol):
    """Adapter interface for turning an EprReportDocument into PDF bytes."""

    def render(self, doc: EprReportDocument) -> bytes: ...
