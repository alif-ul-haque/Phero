"""Async SQLAlchemy 2.0 engine, session factory, and PostgreSQL readiness probe."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from phero.application.ports.readiness import CheckStatus


def create_engine(database_url: str, *, echo: bool = False) -> AsyncEngine:
    """Build an async SQLAlchemy engine with connection liveness pre-ping."""
    return create_async_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Build an async session factory with expire_on_commit disabled."""
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


class PostgresReadinessCheck:
    """ReadinessCheck adapter probing PostgreSQL connectivity via SELECT 1."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def check(self) -> CheckStatus:
        try:
            async with self._engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return CheckStatus(ok=True)
        except Exception as exc:
            return CheckStatus(ok=False, detail=str(exc))
