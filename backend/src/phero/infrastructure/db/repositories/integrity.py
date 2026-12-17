"""SQL lookups for the fraud checks (ML-06)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    ColumnElement,
    Integer,
    and_,
    cast,
    func,
    literal,
    or_,
    select,
    tuple_,
)
from sqlalchemy.dialects.postgresql import BIT
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.integrity import History, PhotoInProgress, PhotoMatch
from phero.application.ports.ml import IntegrityContext
from phero.domain.errors import NotFoundError
from phero.domain.values import DropoffStatus
from phero.infrastructure.db.orm import DropoffImageOrm, DropoffOrm

_VERIFIED = [
    DropoffStatus.APPROVED.value,
    DropoffStatus.PAID.value,
    DropoffStatus.PAYOUT_FAILED.value,
]
_IN_PROGRESS = [DropoffStatus.RECEIVED.value, DropoffStatus.PROCESSING.value]


class SqlAlchemyIntegrityHistory:
    """Of two drop-offs sent at the same moment, only the later one sees the other."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def load(
        self, ctx: IntegrityContext, *, photo_hashes: Sequence[int], day_start: datetime
    ) -> History:
        async with self._session_factory() as session:
            photo = await _own_photo(session, ctx)
            in_progress: tuple[PhotoInProgress, ...] = ()
            nearest = None
            if photo_hashes:
                # This order matters: a photo that is finished in between is found by the second.
                in_progress = await _photos_in_progress(session, photo)
                nearest = await _nearest_photo(session, photo, photo_hashes)
            kg_today, dropoffs_today = await _collector_day(session, ctx, day_start)
            return History(
                photo_received_at=photo.created_at,
                same_photo=await _same_photo(session, photo),
                nearest_photo=nearest,
                photos_in_progress=in_progress,
                collector_kg_today=kg_today,
                collector_dropoffs_today=dropoffs_today,
                shop_dropoffs_last_hour=await _shop_last_hour(session, ctx),
            )


async def _own_photo(session: AsyncSession, ctx: IntegrityContext) -> DropoffImageOrm:
    photo = await session.scalar(
        select(DropoffImageOrm).where(
            DropoffImageOrm.dropoff_id == ctx.dropoff_id,
            DropoffImageOrm.storage_key == ctx.mat_image.storage_key,
        )
    )
    if photo is None:
        raise NotFoundError("The mat photo of this drop-off is not stored.")
    return photo


def _came_first(photo: DropoffImageOrm) -> ColumnElement[bool]:
    """Mat photos of other drop-offs that have a better claim to the pile than this one.

    It compares when the photos arrived, not the drop-offs. Otherwise an old drop-off that waits
    for a retake could reuse a photo that was paid in the meantime. A later photo counts once it
    is verified, so a pile is never paid twice.
    """
    arrived_earlier = tuple_(DropoffImageOrm.created_at, DropoffImageOrm.id) < tuple_(
        literal(photo.created_at), literal(photo.id)
    )
    return and_(
        DropoffImageOrm.kind == "mat",
        DropoffImageOrm.dropoff_id != photo.dropoff_id,
        or_(arrived_earlier, DropoffOrm.status.in_(_VERIFIED)),
    )


async def _same_photo(session: AsyncSession, photo: DropoffImageOrm) -> str | None:
    code: str | None = await session.scalar(
        select(DropoffOrm.code)
        .join(DropoffImageOrm, DropoffImageOrm.dropoff_id == DropoffOrm.id)
        .where(_came_first(photo), DropoffImageOrm.sha256 == photo.sha256)
        .order_by(DropoffImageOrm.created_at)
        .limit(1)
    )
    return code


async def _photos_in_progress(
    session: AsyncSession, photo: DropoffImageOrm
) -> tuple[PhotoInProgress, ...]:
    rows = await session.execute(
        select(DropoffOrm.code, DropoffImageOrm.storage_key)
        .join(DropoffImageOrm, DropoffImageOrm.dropoff_id == DropoffOrm.id)
        .where(
            _came_first(photo),
            DropoffImageOrm.phash_masked.is_(None),
            DropoffOrm.status.in_(_IN_PROGRESS),
        )
    )
    return tuple(PhotoInProgress(row.code, row.storage_key) for row in rows)


async def _nearest_photo(
    session: AsyncSession, photo: DropoffImageOrm, photo_hashes: Sequence[int]
) -> PhotoMatch | None:
    """Scans all stored fingerprints, which is fast enough for the pilot."""
    distances = [
        func.bit_count(cast(DropoffImageOrm.phash_masked.op("#")(cast(h, BigInteger)), BIT(64)))
        for h in photo_hashes
    ]
    distance = cast(func.least(*distances), Integer).label("distance")
    row = (
        await session.execute(
            select(DropoffOrm.code, distance)
            .join(DropoffImageOrm, DropoffImageOrm.dropoff_id == DropoffOrm.id)
            .where(_came_first(photo), DropoffImageOrm.phash_masked.is_not(None))
            .order_by(distance, DropoffImageOrm.created_at)
            .limit(1)
        )
    ).one_or_none()
    return PhotoMatch(row.code, row.distance) if row is not None else None


def _earlier_dropoff(ctx: IntegrityContext) -> ColumnElement[bool]:
    return and_(
        DropoffOrm.id != ctx.dropoff_id,
        tuple_(DropoffOrm.received_at, DropoffOrm.id)
        < tuple_(literal(ctx.received_at), literal(ctx.dropoff_id)),
    )


async def _collector_day(
    session: AsyncSession, ctx: IntegrityContext, day_start: datetime
) -> tuple[Decimal, int]:
    """Kg that count for the daily cap, and the number of earlier drop-offs of that day."""
    earlier = _earlier_dropoff(ctx)
    # Drop-offs still being checked count too, or two large ones sent together both pass.
    counts_for_cap = and_(
        DropoffOrm.id != ctx.dropoff_id,
        or_(
            DropoffOrm.status.in_(_VERIFIED),
            and_(DropoffOrm.status.in_(_IN_PROGRESS), earlier),
        ),
    )
    kg, dropoffs = (
        await session.execute(
            select(
                func.coalesce(func.sum(DropoffOrm.typed_kg).filter(counts_for_cap), 0),
                func.count().filter(earlier),
            ).where(
                DropoffOrm.collector_id == ctx.collector_id,
                DropoffOrm.received_at >= day_start,
                DropoffOrm.received_at < day_start + timedelta(days=1),
            )
        )
    ).one()
    return Decimal(kg), dropoffs


async def _shop_last_hour(session: AsyncSession, ctx: IntegrityContext) -> int:
    count = await session.scalar(
        select(func.count()).where(
            DropoffOrm.shop_id == ctx.shop_id,
            DropoffOrm.received_at > ctx.received_at - timedelta(hours=1),
            _earlier_dropoff(ctx),
        )
    )
    return count or 0
