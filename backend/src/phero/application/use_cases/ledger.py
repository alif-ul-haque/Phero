"""Ledger browse and public hash-chain verification use cases (BE-06, FR-LED-04)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from phero.application.ports.uow import UnitOfWork
from phero.domain.errors import ValidationError
from phero.domain.model.ledger import LedgerEntry, VerifyResult


@dataclass(frozen=True, slots=True)
class LedgerPage:
    """Paginated slice of append-only ledger entries."""

    items: list[LedgerEntry]
    next_cursor: str | None


class ListLedgerEntries:
    """Return a paginated slice of ledger entries ordered by seq ascending (admin)."""

    def __init__(self, *, uow_factory: Callable[[], UnitOfWork]) -> None:
        self._uow_factory = uow_factory

    async def execute(self, *, from_seq: int = 1, limit: int = 50) -> LedgerPage:
        if from_seq < 1:
            raise ValidationError("from_seq must be >= 1.", code="INVALID_SEQ_RANGE")
        if limit < 1 or limit > 200:
            raise ValidationError("limit must be between 1 and 200.", code="INVALID_LIMIT")

        async with self._uow_factory() as uow:
            rows = await uow.ledger.list_entries(from_seq=from_seq, limit=limit + 1)

        if len(rows) > limit:
            page_items = rows[:limit]
            next_cursor: str | None = str(rows[limit].seq)
        else:
            page_items = rows
            next_cursor = None
        return LedgerPage(items=page_items, next_cursor=next_cursor)


class VerifyLedger:
    """Publicly verify hash-chain integrity across an inclusive sequence range (FR-LED-04)."""

    def __init__(self, *, uow_factory: Callable[[], UnitOfWork]) -> None:
        self._uow_factory = uow_factory

    async def execute(
        self,
        *,
        from_seq: int = 1,
        to_seq: int | None = None,
    ) -> VerifyResult:
        if from_seq < 1:
            raise ValidationError("from must be >= 1.", code="INVALID_SEQ_RANGE")
        if to_seq is not None and to_seq < from_seq:
            raise ValidationError(
                "to sequence must be greater than or equal to from sequence.",
                code="INVALID_SEQ_RANGE",
                title="Invalid sequence range",
            )

        async with self._uow_factory() as uow:
            return await uow.ledger.verify(from_seq=from_seq, to_seq=to_seq)
