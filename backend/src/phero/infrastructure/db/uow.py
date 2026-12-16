"""SQLAlchemy 2.0 async UnitOfWork coordinating repositories on one DB transaction."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.infrastructure.db.repositories.dropoffs import SqlAlchemyDropoffRepository
from phero.infrastructure.db.repositories.ledger import SqlAlchemyLedgerRepository
from phero.infrastructure.db.repositories.outbox import SqlAlchemyOutboxRepository
from phero.infrastructure.db.repositories.payouts import SqlAlchemyPayoutRepository


class SqlAlchemyUnitOfWork:
    """Async Unit of Work committing dropoffs, ledger, outbox, and payouts atomically."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self._dropoffs: SqlAlchemyDropoffRepository | None = None
        self._ledger: SqlAlchemyLedgerRepository | None = None
        self._outbox: SqlAlchemyOutboxRepository | None = None
        self._payouts: SqlAlchemyPayoutRepository | None = None
        self._committed = False

    @property
    def dropoffs(self) -> SqlAlchemyDropoffRepository:
        if self._dropoffs is None:
            raise RuntimeError("UnitOfWork must be entered via 'async with' before use")
        return self._dropoffs

    @property
    def ledger(self) -> SqlAlchemyLedgerRepository:
        if self._ledger is None:
            raise RuntimeError("UnitOfWork must be entered via 'async with' before use")
        return self._ledger

    @property
    def outbox(self) -> SqlAlchemyOutboxRepository:
        if self._outbox is None:
            raise RuntimeError("UnitOfWork must be entered via 'async with' before use")
        return self._outbox

    @property
    def payouts(self) -> SqlAlchemyPayoutRepository:
        if self._payouts is None:
            raise RuntimeError("UnitOfWork must be entered via 'async with' before use")
        return self._payouts

    async def __aenter__(self) -> SqlAlchemyUnitOfWork:
        self._session = self._session_factory()
        self._dropoffs = SqlAlchemyDropoffRepository(self._session)
        self._ledger = SqlAlchemyLedgerRepository(self._session)
        self._outbox = SqlAlchemyOutboxRepository(self._session)
        self._payouts = SqlAlchemyPayoutRepository(self._session)
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._session is None:
            return
        try:
            if exc_type is not None or not self._committed:
                await self.rollback()
        finally:
            await self._session.close()
            self._session = None
            self._dropoffs = None
            self._ledger = None
            self._outbox = None
            self._payouts = None
            self._committed = False

    async def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("UnitOfWork is not active")
        await self._session.commit()
        self._committed = True

    async def rollback(self) -> None:
        if self._session is None:
            return
        await self._session.rollback()
        self._committed = False
