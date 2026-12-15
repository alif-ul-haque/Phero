"""SQLAlchemy 2.0 implementation of DropoffRepository."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from phero.application.ports.dropoffs import (
    BrandShareRecord,
    DropoffRecord,
    IntegrityCheckRecord,
)
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.values import DropoffStatus, Kg, RewardType, Taka
from phero.infrastructure.db.orm import DropoffOrm, DropoffShareOrm, IntegrityCheckOrm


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
            idempotency_key=dropoff.idempotency_key,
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
