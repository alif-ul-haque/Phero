"""Unit of Work port ensuring atomic commits across dropoffs, ledger, and outbox."""

from __future__ import annotations

from types import TracebackType
from typing import Protocol

from phero.application.ports.dropoffs import DropoffRepository
from phero.application.ports.ledger import LedgerRepository
from phero.application.ports.outbox import OutboxRepository
from phero.application.ports.payout import PayoutRepository


class UnitOfWork(Protocol):
    """Async transactional boundary (buildplan §3.7, §3.9)."""

    @property
    def dropoffs(self) -> DropoffRepository: ...

    @property
    def ledger(self) -> LedgerRepository: ...

    @property
    def outbox(self) -> OutboxRepository: ...

    @property
    def payouts(self) -> PayoutRepository: ...

    async def __aenter__(self) -> UnitOfWork: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...
