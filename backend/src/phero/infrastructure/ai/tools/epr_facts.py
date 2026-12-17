"""Read-only figures for the EPR assistant (buildplan §4.4).

The company always comes from the login. The language model cannot choose it: no tool has an
argument for it.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from phero.application.ports.brand_queries import BrandQueryRepository, MonthlyTrendRow
from phero.application.use_cases.brand_progress import GetBrandProgress
from phero.domain.services.answer_guards import Fact
from phero.domain.services.epr_progress import CategoryProgressMetrics
from phero.domain.values import EprCategory

_DHAKA = timezone(timedelta(hours=6))
_MONTH = re.compile(r"\d{4}-(?:0[1-9]|1[0-2])")
_MONTHS_BACK = 24
_MONTHS_SHOWN = 6
MAX_EPR_YEAR = 10


def plain(value: Decimal) -> str:
    """A number without zeros at the end: 750.000 becomes 750."""
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def category_facts(row: CategoryProgressMetrics) -> list[Fact]:
    """All figures of one plastic category."""
    name = row.category.value
    facts = [
        Fact(f"collected_kg_{name}", plain(row.collected_kg), "kg"),
        Fact(f"collect_target_pct_{name}", plain(row.collect_target_pct), "pct"),
        Fact(f"recycle_target_pct_{name}", plain(row.recycle_target_pct), "pct"),
    ]
    if row.target_kg > 0:
        missing = max(row.target_kg - row.collected_kg, Decimal(0))
        facts += [
            Fact(f"placed_on_market_kg_{name}", plain(row.placed_on_market_kg), "kg"),
            Fact(f"target_kg_{name}", plain(row.target_kg), "kg"),
            Fact(f"progress_pct_{name}", plain(row.progress_pct), "pct"),
            Fact(f"still_needed_kg_{name}", plain(missing), "kg"),
        ]
    return facts


class EprFacts:
    """The two database tools of the assistant."""

    def __init__(
        self,
        repo: BrandQueryRepository,
        *,
        epr_year_start: date,
        clock: Callable[[], datetime],
    ) -> None:
        self._repo = repo
        self._progress = GetBrandProgress(brand_query_repo=repo, clock=clock)
        self._start = epr_year_start
        self._clock = clock

    def current_epr_year(self) -> int:
        """1 in the first twelve months after the start date, then 2, and so on."""
        today = self._clock().astimezone(_DHAKA).date()
        years = today.year - self._start.year
        if (today.month, today.day) < (self._start.month, self._start.day):
            years -= 1
        return min(max(years + 1, 1), MAX_EPR_YEAR)

    def _months_ago(self, month: str) -> int:
        today = self._clock().astimezone(_DHAKA).date()
        return (today.year - int(month[:4])) * 12 + today.month - int(month[5:])

    async def progress(
        self, company_id: UUID, *, year: int | None, category: EprCategory | None
    ) -> list[Fact]:
        result = await self._progress.execute_for_company(
            company_id, year=year or self.current_epr_year()
        )
        facts = [Fact("epr_year", str(result.epr_year), "count")]
        for row in result.categories:
            if category is None or row.category == category:
                facts += category_facts(row)
        return facts

    async def ledger_summary(self, company_id: UUID, *, month: str | None) -> list[Fact]:
        rows = await self._repo.list_monthly_trend(
            company_id, months=_MONTHS_BACK, now_utc=self._clock()
        )
        if month is not None and _MONTH.fullmatch(month):
            rows = [row for row in rows if row.month == month]
            if not rows and self._months_ago(month) in range(_MONTHS_BACK):
                rows = [MonthlyTrendRow(month=month, collected_kg=Decimal(0), dropoffs_count=0)]
        else:
            rows = rows[-_MONTHS_SHOWN:]
        facts = []
        for row in rows:
            facts += [
                Fact(f"all_categories_collected_kg_{row.month}", plain(row.collected_kg), "kg"),
                Fact(f"accepted_dropoffs_{row.month}", str(row.dropoffs_count), "count"),
            ]
        unattributed = plain(await self._repo.get_unattributed_kg())
        return [*facts, Fact("unattributed_kg_all_brands", unattributed, "kg")]
