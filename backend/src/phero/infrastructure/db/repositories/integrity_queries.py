"""SQLAlchemy implementation of IntegrityQueryRepository for fraud-check queries."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.integrity_queries import ImageHashMatch
from phero.domain.values import DropoffStatus, Kg
from phero.infrastructure.db.orm import DropoffImageOrm, DropoffOrm


class SqlAlchemyIntegrityQueryRepository:
    """Read-only PostgreSQL queries supporting duplicate, daily-cap, and velocity checks."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def find_image_by_sha256(
        self,
        sha256: str,
        *,
        exclude_dropoff_id: UUID | None = None,
    ) -> ImageHashMatch | None:
        async with self._session_factory() as session:
            stmt = (
                select(DropoffImageOrm, DropoffOrm.code)
                .join(DropoffOrm, DropoffOrm.id == DropoffImageOrm.dropoff_id)
                .where(DropoffImageOrm.sha256 == sha256)
            )
            if exclude_dropoff_id is not None:
                stmt = stmt.where(DropoffImageOrm.dropoff_id != exclude_dropoff_id)
            stmt = stmt.order_by(DropoffImageOrm.created_at.asc()).limit(1)
            row = (await session.execute(stmt)).first()
            if row is None:
                return None
            img, code = row
            return ImageHashMatch(
                image_id=img.id,
                dropoff_id=img.dropoff_id,
                dropoff_code=code,
                sha256=img.sha256,
                phash_masked=img.phash_masked,
                created_at=img.created_at,
            )

    async def list_recent_phashes(
        self,
        *,
        since: datetime,
        limit: int = 5000,
        exclude_dropoff_id: UUID | None = None,
    ) -> list[ImageHashMatch]:
        async with self._session_factory() as session:
            stmt = (
                select(DropoffImageOrm, DropoffOrm.code)
                .join(DropoffOrm, DropoffOrm.id == DropoffImageOrm.dropoff_id)
                .where(
                    DropoffImageOrm.phash_masked.is_not(None),
                    DropoffImageOrm.created_at >= since,
                )
            )
            if exclude_dropoff_id is not None:
                stmt = stmt.where(DropoffImageOrm.dropoff_id != exclude_dropoff_id)
            stmt = stmt.order_by(DropoffImageOrm.created_at.desc()).limit(limit)
            rows = (await session.execute(stmt)).all()
            return [
                ImageHashMatch(
                    image_id=img.id,
                    dropoff_id=img.dropoff_id,
                    dropoff_code=code,
                    sha256=img.sha256,
                    phash_masked=img.phash_masked,
                    created_at=img.created_at,
                )
                for img, code in rows
            ]

    async def get_collector_verified_kg_since(
        self,
        collector_id: UUID,
        *,
        since: datetime,
    ) -> Kg:
        async with self._session_factory() as session:
            stmt = select(func.coalesce(func.sum(DropoffOrm.typed_kg), Decimal("0.000"))).where(
                DropoffOrm.collector_id == collector_id,
                DropoffOrm.status.in_((DropoffStatus.APPROVED.value, DropoffStatus.PAID.value)),
                DropoffOrm.decided_at.is_not(None),
                DropoffOrm.decided_at >= since,
            )
            total = (await session.execute(stmt)).scalar_one()
            return Kg(total if isinstance(total, Decimal) else Decimal(str(total)))

    async def count_collector_dropoffs_since(
        self,
        collector_id: UUID,
        *,
        since: datetime,
    ) -> int:
        async with self._session_factory() as session:
            stmt = select(func.count(DropoffOrm.id)).where(
                DropoffOrm.collector_id == collector_id,
                DropoffOrm.received_at >= since,
            )
            count = (await session.execute(stmt)).scalar_one()
            return int(count)

    async def count_shop_dropoffs_since(
        self,
        shop_id: UUID,
        *,
        since: datetime,
    ) -> int:
        async with self._session_factory() as session:
            stmt = select(func.count(DropoffOrm.id)).where(
                DropoffOrm.shop_id == shop_id,
                DropoffOrm.received_at >= since,
            )
            count = (await session.execute(stmt)).scalar_one()
            return int(count)
