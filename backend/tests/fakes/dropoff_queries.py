"""In-memory DropoffQueryRepository fake composed over the existing fake repositories."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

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
    PayoutProviderKind,
    PayoutStatus,
    ShopStatus,
)
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import FakeCollectorRepository, FakeShopRepository


class FakeDropoffQueryRepository:
    """In-memory CQRS read-model fake reading live state from fake write repositories."""

    def __init__(
        self,
        *,
        dropoffs: FakeDropoffRepository,
        shops: FakeShopRepository,
        collectors: FakeCollectorRepository,
        ledger: FakeLedgerRepository,
        brand_names: dict[UUID, str] | None = None,
    ) -> None:
        self._dropoffs = dropoffs
        self._shops = shops
        self._collectors = collectors
        self._ledger = ledger
        self._brand_names: dict[UUID, str] = dict(brand_names) if brand_names else {}
        self._detections: dict[UUID, list[DetectionView]] = {}
        self._payouts: dict[UUID, PayoutView] = {}

    def set_detections(self, dropoff_id: UUID, detections: list[DetectionView]) -> None:
        self._detections[dropoff_id] = list(detections)

    def set_payout(self, dropoff_id: UUID, payout: PayoutView) -> None:
        self._payouts[dropoff_id] = payout

    async def get_detail(self, dropoff_id: UUID) -> DropoffDetailView | None:
        dropoff = await self._dropoffs.get(dropoff_id)
        if dropoff is None:
            return None
        shop = await self._shops.get(dropoff.shop_id)
        collector = await self._collectors.get(dropoff.collector_id)
        if shop is None or collector is None:
            return None

        images = [
            ImageView(
                kind=img.kind,
                attempt=img.attempt,
                storage_key=img.storage_key,
                sha256=img.sha256,
            )
            for img in self._dropoffs.get_images(dropoff_id)
        ]
        shares = [
            ShareView(
                brand=self._brand_names.get(s.brand_id) if s.brand_id is not None else None,
                epr_category=s.epr_category,
                items=s.items,
                share_pct=s.share_pct,
                kg=s.kg.value,
            )
            for s in self._dropoffs.get_shares(dropoff_id)
        ]
        checks = [
            CheckView(
                code=c.code,
                result=c.result,
                value=str(c.value) if c.value is not None else None,
                threshold=str(c.threshold) if c.threshold is not None else None,
            )
            for c in self._dropoffs.get_checks(dropoff_id)
        ]

        payout = self._payouts.get(dropoff_id)
        if payout is None and dropoff.status == DropoffStatus.PAID and dropoff.payout_bdt:
            payout = PayoutView(
                provider=PayoutProviderKind.SIMULATED,
                amount_bdt=dropoff.payout_bdt.value,
                ref="SIM-000001",
                status=PayoutStatus.SENT,
                simulated=True,
            )

        all_entries = await self._ledger.list_entries(from_seq=1, limit=10_000)
        ledger_refs = [
            LedgerRefView(
                seq=e.seq,
                event=e.event_type,
                prev_hash=e.prev_hash,
                hash=e.hash,
            )
            for e in all_entries
            if e.entity_type == "dropoff" and e.entity_id == dropoff_id
        ]

        return DropoffDetailView(
            id=dropoff.id,
            code=dropoff.code,
            status=dropoff.status,
            typed_kg=dropoff.typed_kg.value,
            reward=dropoff.reward,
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
            collector_name=collector.name,
            collector_msisdn_masked=collector.payout_msisdn.masked,
            images=images,
            detections=list(self._detections.get(dropoff_id, [])),
            shares=shares,
            checks=checks,
            reasons=dropoff.reasons,
            decided_at=dropoff.decided_at,
            payout=payout,
            commission_bdt=(
                dropoff.commission_bdt.value if dropoff.commission_bdt is not None else None
            ),
            ledger=ledger_refs,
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
        matching = []
        for dropoff in self._dropoffs.list_all():
            if shop_id is not None and dropoff.shop_id != shop_id:
                continue
            if status is not None and dropoff.status != status:
                continue
            if from_dt is not None and dropoff.received_at < from_dt:
                continue
            if to_dt is not None and dropoff.received_at > to_dt:
                continue
            matching.append(dropoff)

        matching.sort(key=lambda d: d.received_at, reverse=True)
        window = matching[offset : offset + limit + 1]
        has_more = len(window) > limit
        items: list[DropoffSummaryView] = []
        for dropoff in window[:limit]:
            shop = await self._shops.get(dropoff.shop_id)
            collector = await self._collectors.get(dropoff.collector_id)
            if shop is None or collector is None:
                continue
            items.append(
                DropoffSummaryView(
                    id=dropoff.id,
                    code=dropoff.code,
                    status=dropoff.status,
                    typed_kg=dropoff.typed_kg.value,
                    reward=dropoff.reward,
                    payout_bdt=(
                        dropoff.payout_bdt.value if dropoff.payout_bdt is not None else None
                    ),
                    commission_bdt=(
                        dropoff.commission_bdt.value if dropoff.commission_bdt is not None else None
                    ),
                    reasons=dropoff.reasons,
                    shop_id=shop.id,
                    shop_code=shop.code,
                    shop_name=shop.name,
                    collector_id=collector.id,
                    collector_code=collector.code,
                    collector_name=collector.name,
                    collector_msisdn_masked=collector.payout_msisdn.masked,
                    received_at=dropoff.received_at,
                    decided_at=dropoff.decided_at,
                )
            )
        return items, has_more

    async def list_held_details(
        self,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[DropoffDetailView], bool]:
        held = [d for d in self._dropoffs.list_all() if d.status == DropoffStatus.HELD]
        held.sort(key=lambda d: d.received_at)
        window = held[offset : offset + limit + 1]
        has_more = len(window) > limit
        details: list[DropoffDetailView] = []
        for dropoff in window[:limit]:
            detail = await self.get_detail(dropoff.id)
            if detail is not None:
                details.append(detail)
        return details, has_more

    async def get_admin_overview(self, *, today_start_utc: datetime) -> AdminOverviewView:
        pending_shops = len(await self._shops.list_by_status(status=ShopStatus.PENDING, limit=1000))
        all_dropoffs = self._dropoffs.list_all()
        held_reviews = sum(1 for d in all_dropoffs if d.status == DropoffStatus.HELD)
        payout_failures = sum(1 for d in all_dropoffs if d.status == DropoffStatus.PAYOUT_FAILED)
        verified_kg = sum(
            (
                d.typed_kg.value
                for d in all_dropoffs
                if d.status in (DropoffStatus.APPROVED, DropoffStatus.PAID)
                and d.decided_at is not None
                and d.decided_at >= today_start_utc
            ),
            Decimal("0.000"),
        ).quantize(Decimal("0.001"))

        all_entries = await self._ledger.list_entries(from_seq=1, limit=10_000)
        latest = (
            LedgerRefView(
                seq=all_entries[-1].seq,
                event=all_entries[-1].event_type,
                prev_hash=all_entries[-1].prev_hash,
                hash=all_entries[-1].hash,
            )
            if all_entries
            else None
        )
        return AdminOverviewView(
            pending_shops=pending_shops,
            held_reviews=held_reviews,
            payout_failures=payout_failures,
            verified_kg_today=verified_kg,
            latest_ledger=latest,
        )
