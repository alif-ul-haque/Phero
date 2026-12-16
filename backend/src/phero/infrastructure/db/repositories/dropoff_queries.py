"""SQLAlchemy 2.0 CQRS read queries for drop-off evidence and admin overview (BE-07)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.dropoff_queries import (
    AdminOverviewView,
    CheckView,
    DetectionView,
    DropoffDetailView,
    DropoffSummaryView,
    ImageView,
    LedgerRefView,
    PayoutView,
    ShareView,
)
from phero.domain.values import (
    DropoffStatus,
    EprCategory,
    LedgerEventType,
    PayoutProviderKind,
    PayoutStatus,
    Phone,
    RewardType,
)
from phero.infrastructure.db.orm import (
    BrandOrm,
    CollectorOrm,
    DetectionOrm,
    DropoffImageOrm,
    DropoffOrm,
    DropoffShareOrm,
    IntegrityCheckOrm,
    LedgerEntryOrm,
    PayoutOrm,
    ShopOrm,
)


def _mask_collector_phone(collector: CollectorOrm) -> str:
    raw = collector.payout_msisdn or collector.phone
    if not raw:
        return "erased"
    try:
        return Phone(raw).masked
    except ValueError:
        return "01XXX-••XXXX"


class SqlAlchemyDropoffQueryRepository:
    """PostgreSQL read-only query adapter for drop-off details, lists, and admin overview."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def get_detail(self, dropoff_id: UUID) -> DropoffDetailView | None:
        async with self._session_factory() as session:
            base_stmt = (
                select(DropoffOrm, ShopOrm, CollectorOrm)
                .join(ShopOrm, ShopOrm.id == DropoffOrm.shop_id)
                .join(CollectorOrm, CollectorOrm.id == DropoffOrm.collector_id)
                .where(DropoffOrm.id == dropoff_id)
            )
            row = (await session.execute(base_stmt)).first()
            if row is None:
                return None
            dropoff, shop, collector = row

            img_rows = (
                (
                    await session.execute(
                        select(DropoffImageOrm)
                        .where(DropoffImageOrm.dropoff_id == dropoff_id)
                        .order_by(DropoffImageOrm.attempt.asc(), DropoffImageOrm.created_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            image_ids = [img.id for img in img_rows]

            det_views: list[DetectionView] = []
            if image_ids:
                det_stmt = (
                    select(DetectionOrm, BrandOrm.key)
                    .outerjoin(BrandOrm, BrandOrm.id == DetectionOrm.brand_id)
                    .where(DetectionOrm.image_id.in_(image_ids))
                )
                for det, brand_key in (await session.execute(det_stmt)).all():
                    det_views.append(
                        DetectionView(
                            cls=det.cls,
                            conf=float(det.conf),
                            box=(float(det.x1), float(det.y1), float(det.x2), float(det.y2)),
                            brand=brand_key,
                            brand_conf=float(det.brand_conf)
                            if det.brand_conf is not None
                            else None,
                            brand_source=det.brand_source,
                        )
                    )

            share_stmt = (
                select(DropoffShareOrm, BrandOrm.key)
                .outerjoin(BrandOrm, BrandOrm.id == DropoffShareOrm.brand_id)
                .where(DropoffShareOrm.dropoff_id == dropoff_id)
            )
            share_views = [
                ShareView(
                    brand=brand_key,
                    epr_category=EprCategory(share.epr_category),
                    items=share.items,
                    share_pct=share.share_pct,
                    kg=share.kg,
                )
                for share, brand_key in (await session.execute(share_stmt)).all()
            ]

            check_rows = (
                (
                    await session.execute(
                        select(IntegrityCheckOrm)
                        .where(IntegrityCheckOrm.dropoff_id == dropoff_id)
                        .order_by(IntegrityCheckOrm.id.asc())
                    )
                )
                .scalars()
                .all()
            )
            check_views = [
                CheckView(
                    code=chk.code,
                    result=chk.result,
                    value=chk.value,
                    threshold=chk.threshold,
                )
                for chk in check_rows
            ]

            payout_row = (
                await session.execute(
                    select(PayoutOrm).where(PayoutOrm.dropoff_id == dropoff_id).limit(1)
                )
            ).scalar_one_or_none()
            payout_view = (
                PayoutView(
                    provider=PayoutProviderKind(payout_row.provider),
                    amount_bdt=payout_row.amount_bdt,
                    ref=payout_row.provider_ref,
                    status=PayoutStatus(payout_row.status),
                    simulated=payout_row.provider != PayoutProviderKind.BKASH_SANDBOX.value,
                )
                if payout_row is not None
                else None
            )

            ledger_rows = (
                (
                    await session.execute(
                        select(LedgerEntryOrm)
                        .where(
                            LedgerEntryOrm.entity_type == "dropoff",
                            LedgerEntryOrm.entity_id == dropoff_id,
                        )
                        .order_by(LedgerEntryOrm.seq.asc())
                    )
                )
                .scalars()
                .all()
            )
            ledger_views = [
                LedgerRefView(
                    seq=entry.seq,
                    event=LedgerEventType(entry.event_type),
                    prev_hash=entry.prev_hash,
                    hash=entry.hash,
                )
                for entry in ledger_rows
            ]

            return DropoffDetailView(
                id=dropoff.id,
                code=dropoff.code,
                status=DropoffStatus(dropoff.status),
                typed_kg=dropoff.typed_kg,
                reward=RewardType(dropoff.reward),
                all_items_on_mat=dropoff.all_items_on_mat,
                retakes=dropoff.retakes,
                gps_lat=dropoff.gps_lat,
                gps_lng=dropoff.gps_lng,
                gps_distance_m=dropoff.gps_distance_m,
                shop_id=shop.id,
                shop_code=shop.code,
                shop_name=shop.name,
                collector_id=collector.id,
                collector_code=collector.code,
                collector_name=collector.name or "",
                collector_msisdn_masked=_mask_collector_phone(collector),
                images=[
                    ImageView(
                        kind=img.kind,
                        attempt=img.attempt,
                        storage_key=img.storage_key,
                        sha256=img.sha256,
                    )
                    for img in img_rows
                ],
                detections=det_views,
                shares=share_views,
                checks=check_views,
                reasons=tuple(dropoff.reasons),
                decided_at=dropoff.decided_at,
                payout=payout_view,
                commission_bdt=dropoff.commission_bdt,
                ledger=ledger_views,
                model_versions=dict(dropoff.model_versions),
                received_at=dropoff.received_at,
            )

    async def list_summaries(
        self,
        *,
        shop_id: UUID | None,
        status: DropoffStatus | None,
        from_dt: datetime | None,
        to_dt: datetime | None,
        limit: int,
        offset: int,
    ) -> tuple[list[DropoffSummaryView], bool]:
        async with self._session_factory() as session:
            stmt = (
                select(DropoffOrm, ShopOrm, CollectorOrm)
                .join(ShopOrm, ShopOrm.id == DropoffOrm.shop_id)
                .join(CollectorOrm, CollectorOrm.id == DropoffOrm.collector_id)
            )
            if shop_id is not None:
                stmt = stmt.where(DropoffOrm.shop_id == shop_id)
            if status is not None:
                stmt = stmt.where(DropoffOrm.status == status.value)
            if from_dt is not None:
                stmt = stmt.where(DropoffOrm.received_at >= from_dt)
            if to_dt is not None:
                stmt = stmt.where(DropoffOrm.received_at <= to_dt)

            stmt = stmt.order_by(DropoffOrm.received_at.desc()).offset(offset).limit(limit + 1)
            rows = (await session.execute(stmt)).all()
            has_more = len(rows) > limit
            sliced = rows[:limit]
            items = [
                DropoffSummaryView(
                    id=dropoff.id,
                    code=dropoff.code,
                    status=DropoffStatus(dropoff.status),
                    typed_kg=dropoff.typed_kg,
                    reward=RewardType(dropoff.reward),
                    payout_bdt=dropoff.payout_bdt,
                    commission_bdt=dropoff.commission_bdt,
                    reasons=tuple(dropoff.reasons),
                    shop_id=shop.id,
                    shop_code=shop.code,
                    shop_name=shop.name,
                    collector_id=collector.id,
                    collector_code=collector.code,
                    collector_name=collector.name or "",
                    collector_msisdn_masked=_mask_collector_phone(collector),
                    received_at=dropoff.received_at,
                    decided_at=dropoff.decided_at,
                )
                for dropoff, shop, collector in sliced
            ]
            return items, has_more

    async def list_held_details(
        self,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[DropoffDetailView], bool]:
        async with self._session_factory() as session:
            stmt = (
                select(DropoffOrm.id)
                .where(DropoffOrm.status == DropoffStatus.HELD.value)
                .order_by(DropoffOrm.received_at.asc())
                .offset(offset)
                .limit(limit + 1)
            )
            ids = list((await session.execute(stmt)).scalars().all())
        has_more = len(ids) > limit
        details: list[DropoffDetailView] = []
        for dropoff_id in ids[:limit]:
            detail = await self.get_detail(dropoff_id)
            if detail is not None:
                details.append(detail)
        return details, has_more

    async def get_admin_overview(self, *, today_start_utc: datetime) -> AdminOverviewView:
        async with self._session_factory() as session:
            pending_shops = (
                await session.execute(
                    select(func.count(ShopOrm.id)).where(ShopOrm.status == "pending")
                )
            ).scalar_one()
            held_reviews = (
                await session.execute(
                    select(func.count(DropoffOrm.id)).where(DropoffOrm.status == "held")
                )
            ).scalar_one()
            payout_failures = (
                await session.execute(
                    select(func.count(DropoffOrm.id)).where(DropoffOrm.status == "payout_failed")
                )
            ).scalar_one()
            verified_kg_raw = (
                await session.execute(
                    select(func.coalesce(func.sum(DropoffOrm.typed_kg), Decimal("0.000"))).where(
                        DropoffOrm.status.in_(["approved", "paid"]),
                        DropoffOrm.decided_at >= today_start_utc,
                    )
                )
            ).scalar_one()
            head_row = (
                await session.execute(
                    select(LedgerEntryOrm).order_by(LedgerEntryOrm.seq.desc()).limit(1)
                )
            ).scalar_one_or_none()
            latest_ledger = (
                LedgerRefView(
                    seq=head_row.seq,
                    event=LedgerEventType(head_row.event_type),
                    prev_hash=head_row.prev_hash,
                    hash=head_row.hash,
                )
                if head_row is not None
                else None
            )
            return AdminOverviewView(
                pending_shops=int(pending_shops),
                held_reviews=int(held_reviews),
                payout_failures=int(payout_failures),
                verified_kg_today=Decimal(str(verified_kg_raw)).quantize(Decimal("0.001")),
                latest_ledger=latest_ledger,
            )
