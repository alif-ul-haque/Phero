"""The summary paragraph of the EPR report (AG-07, FR-EPR-05)."""

from __future__ import annotations

import io
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from phero.application.rate_limit import RateLimiter
from phero.domain.errors import RateLimitedError
from phero.domain.services.epr_progress import compute_category_progress
from phero.domain.services.epr_report import EprReportDocument, build_deterministic_narrative
from phero.domain.values import EprCategory
from phero.infrastructure.ai.agent.epr.narrative import LlmReportNarrator
from phero.infrastructure.reports import FpdfEprReportPdfRenderer
from tests.fakes.assistant import ScriptedLlm

DOC = EprReportDocument(
    company_id=uuid4(),
    company_name="Secret Company Name Ltd",
    epr_year=1,
    generated_at=datetime(2026, 12, 17, tzinfo=UTC),
    categories=tuple(
        compute_category_progress(
            category,
            placed_on_market_kg=Decimal(placed),
            collect_target_pct=Decimal("15"),
            recycle_target_pct=Decimal("7.5"),
            collected_kg=Decimal(collected),
        )
        for category, placed, collected in (
            (EprCategory.FLEXIBLE, "10000", "750"),
            (EprCategory.RIGID, "4000", "610.5"),
            (EprCategory.EPS, "0", "0"),
        )
    ),
    unattributed_kg=Decimal("88.4"),
    thanas=(),
    skus=(),
    ledger_ok=True,
    ledger_latest_seq=7,
    ledger_latest_hash="a" * 64,
    ledger_refs=(),
)
GOOD = (
    "In EPR year 1, 1,360.5 kg was collected in total. For flexible plastic, 750 kg was collected "
    "against a target of 1,500 kg. Unattributed plastic was 88.4 kg and belongs to no brand."
)


async def write(*drafts: str) -> tuple[str | None, ScriptedLlm]:
    llm = ScriptedLlm(*drafts)
    return await LlmReportNarrator(llm, budget_s=5).write(DOC), llm


async def test_checked_text_is_marked_as_written_by_ai() -> None:
    text, llm = await write(GOOD)
    assert text == f"[Written by AI (scripted), every number checked] {GOOD}"
    assert "Secret Company" not in llm.prompts[0].user


@pytest.mark.parametrize(
    "bad",
    [
        "The company collected 999 kg in total.",
        "The company has met its target for flexible plastic.",
        "The company fully complies with the guideline.",
        "See [EPR-10(1)] for details.",
        "মোট 750 কেজি সংগ্রহ হয়েছে।",
        "",
        "Plastic was collected. " * 80,
    ],
)
async def test_wrong_numbers_and_judgements_are_sent_back(bad: str) -> None:
    text, llm = await write(bad, GOOD)
    assert text is not None and text.endswith(GOOD)
    assert "problems_with_last_draft" in llm.prompts[1].user


async def test_the_template_is_used_when_no_draft_is_good() -> None:
    assert (await write("999 kg", "998 kg", "997 kg", GOOD))[0] is None
    assert (await write())[0] is None


def test_the_pdf_prints_the_checked_text_or_the_template() -> None:
    render = FpdfEprReportPdfRenderer().render
    assert render(replace(DOC, narrative="[Written by AI] short")).startswith(b"%PDF")
    assert len(render(DOC)) != len(render(replace(DOC, narrative="[Written by AI] short")))
    assert "[Deterministic template" in build_deterministic_narrative(DOC)
    assert io.BytesIO(render(DOC)).read(4) == b"%PDF"


def test_the_rate_limit_counts_per_user_and_forgets_after_a_minute() -> None:
    clock = [0.0]
    limiter = RateLimiter(limit=2, now=lambda: clock[0])
    limiter.use("a")
    limiter.use("a")
    limiter.use("b")
    with pytest.raises(RateLimitedError):
        limiter.use("a")
    clock[0] = 60.0
    limiter.use("a")
