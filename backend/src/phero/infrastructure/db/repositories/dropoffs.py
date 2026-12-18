"""SQLAlchemy 2.0 implementation of DropoffRepository."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from phero.application.ports.dropoffs import (
    BrandShareRecord,
    DetectionRecord,
    DropoffImageRecord,
    DropoffRecord,
    IntegrityCheckRecord,
    ReviewRecord,
)
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.values import DropoffStatus, Kg, RewardType, Taka
from phero.infrastructure.db.orm import (
    DetectionOrm,
    DropoffImageOrm,
    DropoffOrm,
    DropoffShareOrm,
    IntegrityCheckOrm,
    ReviewOrm,
    ShopOrm,
)

_CODE_LOCK_SQL = text("SELECT pg_advisory_xact_lock(hashtext('phero_dropoff_code'))")


def _to_record(row: DropoffOrm) -> DropoffRecord:
    return DropoffRecord(
        id=row.id,
        code=row.code,
        shop_id=row.shop_id,
        collector_id=row.collector_id,
        typed_kg=Kg(row.typed_kg),
        all_items_on_mat=row.all_items_on_mat,
        reward=RewardType(row.reward),
        status=DropoffStatus(row.status),
        idempotency_key=row.idempotency_key,
        received_at=row.received_at,
        reasons=tuple(row.reasons),
        decided_at=row.decided_at,
        payout_bdt=Taka(row.payout_bdt) if row.payout_bdt is not None else None,
        commission_bdt=Taka(row.commission_bdt) if row.commission_bdt is not None else None,
        retakes=row.retakes,
        gps_lat=row.gps_lat,
        gps_lng=row.gps_lng,
        gps_distance_m=row.gps_distance_m,
        exif_taken_at=row.exif_taken_at,
        captured_at=row.captured_at,
        agent_thread_id=row.agent_thread_id,
        model_versions=dict(row.model_versions),
    )


class SqlAlchemyDropoffRepository:
    """PostgreSQL drop-off repository backed by an AsyncSession."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, dropoff: DropoffRecord) -> DropoffRecord:
        row = DropoffOrm(
            id=dropoff.id,
            code=dropoff.code,
            shop_id=dropoff.shop_id,
            collector_id=dropoff.collector_id,
            typed_kg=dropoff.typed_kg.value,
            all_items_on_mat=dropoff.all_items_on_mat,
            reward=dropoff.reward.value,
            status=dropoff.status.value,
            reasons=list(dropoff.reasons),
            received_at=dropoff.received_at,
            decided_at=dropoff.decided_at,
            payout_bdt=dropoff.payout_bdt.value if dropoff.payout_bdt is not None else None,
            commission_bdt=(
                dropoff.commission_bdt.value if dropoff.commission_bdt is not None else None
            ),
            retakes=dropoff.retakes,
            gps_lat=dropoff.gps_lat,
            gps_lng=dropoff.gps_lng,
            gps_distance_m=dropoff.gps_distance_m,
            exif_taken_at=dropoff.exif_taken_at,
            captured_at=dropoff.captured_at,
            idempotency_key=dropoff.idempotency_key,
            agent_thread_id=dropoff.agent_thread_id,
            model_versions=dict(dropoff.model_versions),
        )
        self._session.add(row)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            err_msg = str(exc.orig) if exc.orig is not None else str(exc)
            if "uq_dropoffs_shop_idempotency" in err_msg or "idempotency_key" in err_msg:
                raise ConflictError(
                    f"Dropoff already exists for idempotency key {dropoff.idempotency_key}",
                    code="DUPLICATE_IDEMPOTENCY_KEY",
                ) from exc
            raise
        return _to_record(row)

    async def add_images(
        self,
        dropoff_id: UUID,
        images: list[DropoffImageRecord],
    ) -> None:
        row = await self._session.get(DropoffOrm, dropoff_id)
        if row is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        for img in images:
            self._session.add(
                DropoffImageOrm(
                    id=img.id,
                    dropoff_id=dropoff_id,
                    kind=img.kind,
                    attempt=img.attempt,
                    storage_key=img.storage_key,
                    sha256=img.sha256,
                    phash_masked=img.phash_masked,
                    width=img.width,
                    height=img.height,
                )
            )
        await self._session.flush()

    async def list_images(self, dropoff_id: UUID) -> list[DropoffImageRecord]:
        stmt = (
            select(DropoffImageOrm)
            .where(DropoffImageOrm.dropoff_id == dropoff_id)
            .order_by(DropoffImageOrm.kind, DropoffImageOrm.attempt)
        )
        return [
            DropoffImageRecord(
                id=row.id,
                dropoff_id=row.dropoff_id,
                kind=row.kind,
                attempt=row.attempt,
                storage_key=row.storage_key,
                sha256=row.sha256,
                width=row.width,
                height=row.height,
                phash_masked=row.phash_masked,
            )
            for row in (await self._session.execute(stmt)).scalars()
        ]

    async def update_image_phash(self, image_id: UUID, phash_masked: int) -> None:
        img = await self._session.get(DropoffImageOrm, image_id)
        if img is None:
            raise NotFoundError(f"Dropoff image not found: {image_id}")
        img.phash_masked = phash_masked
        await self._session.flush()

    async def get(self, dropoff_id: UUID) -> DropoffRecord | None:
        row = await self._session.get(DropoffOrm, dropoff_id)
        return _to_record(row) if row is not None else None

    async def get_by_idempotency_key(
        self,
        shop_id: UUID,
        idempotency_key: str,
    ) -> DropoffRecord | None:
        stmt = select(DropoffOrm).where(
            DropoffOrm.shop_id == shop_id,
            DropoffOrm.idempotency_key == idempotency_key,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_record(row) if row is not None else None

    async def list_unfinished(self, *, limit: int = 20) -> list[UUID]:
        stmt = (
            select(DropoffOrm.id)
            .where(
                DropoffOrm.status.in_(
                    [
                        DropoffStatus.RECEIVED.value,
                        DropoffStatus.PROCESSING.value,
                        DropoffStatus.APPROVED.value,
                    ]
                ),
                DropoffOrm.seed.is_(False),
            )
            .order_by(DropoffOrm.received_at)
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars())

    async def mark_processing(self, dropoff_id: UUID) -> None:
        await self._session.execute(
            update(DropoffOrm)
            .where(
                DropoffOrm.id == dropoff_id,
                DropoffOrm.status == DropoffStatus.RECEIVED.value,
            )
            .values(status=DropoffStatus.PROCESSING.value)
        )

    async def next_code(self) -> str:
        # Until the commit, the next drop-off waits here. Otherwise two get the same number (E5).
        await self._session.execute(_CODE_LOCK_SQL)
        count = (await self._session.execute(select(func.count(DropoffOrm.id)))).scalar_one()
        return f"D-{count + 1044:04d}"

    async def update_decision(
        self,
        dropoff_id: UUID,
        *,
        status: DropoffStatus,
        reasons: tuple[str, ...],
        decided_at: datetime,
        payout_bdt: Taka | None = None,
        commission_bdt: Taka | None = None,
    ) -> DropoffRecord:
        row = await self._session.get(DropoffOrm, dropoff_id)
        if row is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        row.status = status.value
        row.reasons = list(reasons)
        row.decided_at = decided_at
        if payout_bdt is not None:
            row.payout_bdt = payout_bdt.value
        if commission_bdt is not None:
            row.commission_bdt = commission_bdt.value
        await self._session.flush()
        return _to_record(row)

    async def save_shares(
        self,
        dropoff_id: UUID,
        shares: list[BrandShareRecord],
    ) -> None:
        row = await self._session.get(DropoffOrm, dropoff_id)
        if row is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        await self._session.execute(
            delete(DropoffShareOrm).where(DropoffShareOrm.dropoff_id == dropoff_id)
        )
        for share in shares:
            self._session.add(
                DropoffShareOrm(
                    dropoff_id=dropoff_id,
                    brand_id=share.brand_id,
                    sku_id=share.sku_id,
                    epr_category=share.epr_category.value,
                    items=share.items,
                    share_pct=share.share_pct,
                    kg=share.kg.value,
                )
            )
        await self._session.flush()

    async def save_checks(
        self,
        dropoff_id: UUID,
        checks: list[IntegrityCheckRecord],
    ) -> None:
        row = await self._session.get(DropoffOrm, dropoff_id)
        if row is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        for check in checks:
            self._session.add(
                IntegrityCheckOrm(
                    dropoff_id=dropoff_id,
                    code=check.code,
                    result=check.result,
                    value=str(check.value) if check.value is not None else None,
                    threshold=str(check.threshold) if check.threshold is not None else None,
                    detail=check.detail,
                )
            )
        await self._session.flush()

    async def save_detections(
        self,
        image_id: UUID,
        detections: list[DetectionRecord],
    ) -> None:
        await self._session.execute(delete(DetectionOrm).where(DetectionOrm.image_id == image_id))
        for item in detections:
            x1, y1, x2, y2 = item.box
            self._session.add(
                DetectionOrm(
                    image_id=image_id,
                    cls=item.cls,
                    conf=item.conf,
                    x1=x1,
                    y1=y1,
                    x2=x2,
                    y2=y2,
                    brand_id=item.brand_id,
                    brand_conf=item.brand_conf,
                    brand_source=item.brand_source,
                    model_version=item.model_version,
                )
            )
        await self._session.flush()

    async def save_analysis(
        self,
        dropoff_id: UUID,
        *,
        expected_kg: Decimal | None,
        anomaly_score: float | None,
        gps_distance_m: float | None = None,
        scale_kg: Decimal | None = None,
        model_versions: dict[str, str],
    ) -> None:
        row = await self._session.get(DropoffOrm, dropoff_id)
        if row is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        row.expected_kg = expected_kg
        row.anomaly_score = anomaly_score
        row.gps_distance_m = gps_distance_m
        row.scale_kg = scale_kg
        row.model_versions = dict(model_versions)
        await self._session.flush()

    async def find_review(self, dropoff_id: UUID) -> ReviewRecord | None:
        stmt = select(ReviewOrm).where(ReviewOrm.dropoff_id == dropoff_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return None
        return ReviewRecord(
            id=row.id,
            dropoff_id=row.dropoff_id,
            reviewer_id=row.reviewer_id,
            decision=row.decision,
            note=row.note,
            decided_at=row.decided_at,
        )

    async def save_review(self, review: ReviewRecord) -> ReviewRecord:
        row = ReviewOrm(
            id=review.id,
            dropoff_id=review.dropoff_id,
            reviewer_id=review.reviewer_id,
            decision=review.decision,
            note=review.note,
            decided_at=review.decided_at,
        )
        self._session.add(row)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "This drop-off has already been reviewed.",
                code="DROPOFF_NOT_HELD",
            ) from exc
        return review

    async def add_shop_bin_kg(self, shop_id: UUID, delta_kg: Kg) -> Kg:
        stmt = (
            update(ShopOrm)
            .where(ShopOrm.id == shop_id)
            .values(bin_current_kg=ShopOrm.bin_current_kg + delta_kg.value)
            .returning(ShopOrm.bin_current_kg)
        )
        new_kg = (await self._session.execute(stmt)).scalar_one_or_none()
        if new_kg is None:
            raise NotFoundError(f"Shop not found: {shop_id}")
        await self._session.flush()
        return Kg(new_kg)

    async def record_retake(
        self,
        dropoff_id: UUID,
        *,
        image: DropoffImageRecord,
        exif_taken_at: datetime | None = None,
    ) -> DropoffRecord:
        row = await self._session.get(DropoffOrm, dropoff_id)
        if row is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        self._session.add(
            DropoffImageOrm(
                id=image.id,
                dropoff_id=dropoff_id,
                kind=image.kind,
                attempt=image.attempt,
                storage_key=image.storage_key,
                sha256=image.sha256,
                phash_masked=image.phash_masked,
                width=image.width,
                height=image.height,
            )
        )
        row.retakes += 1
        row.status = DropoffStatus.PROCESSING.value
        row.exif_taken_at = exif_taken_at
        await self._session.flush()
        return _to_record(row)
