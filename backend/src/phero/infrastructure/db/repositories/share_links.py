"""SQLAlchemy 2.0 implementation of ShareLinkRepository (BE-14, FR-LED-06)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.share_links import ShareLinkRecord
from phero.domain.errors import NotFoundError
from phero.infrastructure.db.orm import ShareLinkOrm


def _to_record(row: ShareLinkOrm) -> ShareLinkRecord:
    return ShareLinkRecord(
        id=row.id,
        company_id=row.company_id,
        token_hash=row.token_hash,
        created_by=row.created_by,
        expires_at=row.expires_at,
        created_at=row.created_at,
        revoked_at=row.revoked_at,
    )


class SqlAlchemyShareLinkRepository:
    """PostgreSQL share-link repository storing only SHA-256 token hashes."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def create(self, link: ShareLinkRecord) -> ShareLinkRecord:
        async with self._session_factory() as session:
            row = ShareLinkOrm(
                id=link.id,
                company_id=link.company_id,
                token_hash=link.token_hash,
                created_by=link.created_by,
                expires_at=link.expires_at,
                revoked_at=link.revoked_at,
                created_at=link.created_at,
            )
            session.add(row)
            await session.commit()
            return _to_record(row)

    async def list_by_company(self, company_id: UUID) -> list[ShareLinkRecord]:
        async with self._session_factory() as session:
            stmt = (
                select(ShareLinkOrm)
                .where(ShareLinkOrm.company_id == company_id)
                .order_by(ShareLinkOrm.created_at.desc())
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [_to_record(row) for row in rows]

    async def get_by_id(self, link_id: UUID) -> ShareLinkRecord | None:
        async with self._session_factory() as session:
            row = await session.get(ShareLinkOrm, link_id)
            return _to_record(row) if row is not None else None

    async def get_by_token_hash(self, token_hash: str) -> ShareLinkRecord | None:
        async with self._session_factory() as session:
            stmt = select(ShareLinkOrm).where(ShareLinkOrm.token_hash == token_hash)
            row = (await session.execute(stmt)).scalar_one_or_none()
            return _to_record(row) if row is not None else None

    async def revoke(self, link_id: UUID, *, revoked_at: datetime) -> ShareLinkRecord:
        async with self._session_factory() as session:
            row = await session.get(ShareLinkOrm, link_id)
            if row is None:
                raise NotFoundError("Share link not found.")
            row.revoked_at = revoked_at
            await session.commit()
            return _to_record(row)
