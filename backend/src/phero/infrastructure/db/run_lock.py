"""One-at-a-time lock per drop-off, based on PostgreSQL advisory locks."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine

_POLL_S = 0.25


class PostgresRunLock:
    """Works across processes. If the holder dies, PostgreSQL frees the lock by itself.

    The lock uses one database connection for as long as it is held.
    """

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @asynccontextmanager
    async def hold(self, entity_id: UUID, *, wait_s: float) -> AsyncIterator[bool]:
        key = int.from_bytes(entity_id.bytes[:8], "big", signed=True)
        deadline = asyncio.get_running_loop().time() + wait_s
        async with self._engine.connect() as connection:
            # Autocommit, so no transaction stays open while the agent works.
            conn = await connection.execution_options(isolation_level="AUTOCOMMIT")
            while not await conn.scalar(select(func.pg_try_advisory_lock(key))):
                if asyncio.get_running_loop().time() >= deadline:
                    yield False
                    return
                await asyncio.sleep(_POLL_S)
            try:
                yield True
            finally:
                await conn.execute(select(func.pg_advisory_unlock(key)))
