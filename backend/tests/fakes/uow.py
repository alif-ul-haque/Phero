"""Transactional in-memory UnitOfWork fake with automatic rollback semantics."""

from __future__ import annotations

from types import TracebackType
from uuid import UUID

from phero.application.ports.outbox import OutboxMessage
from phero.domain.model.ledger import LedgerEntry
from tests.fakes.dropoffs import FakeDropoffRepository, _DropoffSnapshot
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.outbox import FakeOutboxRepository


class FakeUnitOfWork:
    """In-memory Unit of Work matching PostgreSQL transactional atomicity for unit tests."""

    def __init__(
        self,
        *,
        dropoffs: FakeDropoffRepository | None = None,
        ledger: FakeLedgerRepository | None = None,
        outbox: FakeOutboxRepository | None = None,
    ) -> None:
        self._dropoffs = dropoffs or FakeDropoffRepository()
        self._ledger = ledger or FakeLedgerRepository()
        self._outbox = outbox or FakeOutboxRepository()
        self._committed = False
        self._dropoffs_snap: _DropoffSnapshot | None = None
        self._ledger_snap: list[LedgerEntry] | None = None
        self._outbox_snap: dict[UUID, OutboxMessage] | None = None

    @property
    def dropoffs(self) -> FakeDropoffRepository:
        return self._dropoffs

    @property
    def ledger(self) -> FakeLedgerRepository:
        return self._ledger

    @property
    def outbox(self) -> FakeOutboxRepository:
        return self._outbox

    async def __aenter__(self) -> FakeUnitOfWork:
        self._committed = False
        self._dropoffs_snap = self._dropoffs.snapshot()
        self._ledger_snap = self._ledger.snapshot()
        self._outbox_snap = self._outbox.snapshot()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if exc_type is not None or not self._committed:
            await self.rollback()

    async def commit(self) -> None:
        self._committed = True

    async def rollback(self) -> None:
        if self._dropoffs_snap is not None:
            self._dropoffs.restore(self._dropoffs_snap)
        if self._ledger_snap is not None:
            self._ledger.restore(self._ledger_snap)
        if self._outbox_snap is not None:
            self._outbox.restore(self._outbox_snap)
        self._committed = False
