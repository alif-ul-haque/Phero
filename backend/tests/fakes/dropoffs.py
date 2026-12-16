"""In-memory fake implementing DropoffRepository."""

from __future__ import annotations

import copy
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from phero.application.ports.dropoffs import (
    BrandShareRecord,
    DetectionRecord,
    DropoffImageRecord,
    DropoffRecord,
    IntegrityCheckRecord,
    ReviewRecord,
)
from phero.application.ports.network import ShopRecord
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.values import DropoffStatus, Kg, Taka
from tests.fakes.network import FakeShopRepository

_DropoffSnapshot = tuple[
    dict[UUID, DropoffRecord],
    dict[UUID, list[DropoffImageRecord]],
    dict[UUID, list[BrandShareRecord]],
    dict[UUID, list[IntegrityCheckRecord]],
    dict[UUID, list[DetectionRecord]],
    dict[UUID, ReviewRecord],
    dict[UUID, list[DetectionRecord]],
    dict[UUID, dict[str, Any]],
]


class FakeDropoffRepository:
    """In-memory drop-off store enforcing unique (shop_id, idempotency_key)."""

    def __init__(self, *, shops: FakeShopRepository | None = None) -> None:
        self._shops = shops
        self._dropoffs: dict[UUID, DropoffRecord] = {}
        self._images: dict[UUID, list[DropoffImageRecord]] = {}
        self._shares: dict[UUID, list[BrandShareRecord]] = {}
        self._checks: dict[UUID, list[IntegrityCheckRecord]] = {}
        self._detections: dict[UUID, list[DetectionRecord]] = {}
        self._reviews: dict[UUID, ReviewRecord] = {}
        self._detections: dict[UUID, list[DetectionRecord]] = {}
        self._analysis: dict[UUID, dict[str, Any]] = {}
        self._code_counter = 1043

    def snapshot(self) -> _DropoffSnapshot:
        shops_snap = copy.deepcopy(self._shops._shops) if self._shops is not None else None
        return (
            copy.deepcopy(self._dropoffs),
            copy.deepcopy(self._images),
            copy.deepcopy(self._shares),
            copy.deepcopy(self._checks),
            copy.deepcopy(self._detections),
            copy.deepcopy(self._reviews),
            copy.deepcopy(self._detections),
            copy.deepcopy(self._analysis),
        )

    def restore(self, snapshot: _DropoffSnapshot) -> None:
        (
            self._dropoffs,
            self._images,
            self._shares,
            self._checks,
            self._reviews,
            self._detections,
            self._analysis,
        ) = snapshot

    async def add(self, dropoff: DropoffRecord) -> DropoffRecord:
        existing = await self.get_by_idempotency_key(dropoff.shop_id, dropoff.idempotency_key)
        if existing is not None:
            raise ConflictError(
                f"Dropoff already exists for idempotency key {dropoff.idempotency_key}",
                code="DUPLICATE_IDEMPOTENCY_KEY",
            )
        self._dropoffs[dropoff.id] = dropoff
        return dropoff

    async def add_images(
        self,
        dropoff_id: UUID,
        images: list[DropoffImageRecord],
    ) -> None:
        if dropoff_id not in self._dropoffs:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        self._images.setdefault(dropoff_id, []).extend(images)

    async def list_images(self, dropoff_id: UUID) -> list[DropoffImageRecord]:
        return sorted(self.get_images(dropoff_id), key=lambda i: (i.kind, i.attempt))

    async def list_unfinished(self, *, limit: int = 20) -> list[UUID]:
        working = (DropoffStatus.RECEIVED, DropoffStatus.PROCESSING, DropoffStatus.APPROVED)
        rows = [d for d in self._dropoffs.values() if d.status in working]
        return [d.id for d in sorted(rows, key=lambda d: d.received_at)][:limit]

    async def mark_processing(self, dropoff_id: UUID) -> None:
        record = self._dropoffs.get(dropoff_id)
        if record is not None and record.status is DropoffStatus.RECEIVED:
            self._dropoffs[dropoff_id] = replace(record, status=DropoffStatus.PROCESSING)

    async def save_detections(self, image_id: UUID, detections: list[DetectionRecord]) -> None:
        self._detections[image_id] = list(detections)

    async def save_analysis(
        self,
        dropoff_id: UUID,
        *,
        expected_kg: Decimal | None,
        anomaly_score: float | None,
        model_versions: dict[str, str],
    ) -> None:
        self._dropoffs[dropoff_id] = replace(
            self._dropoffs[dropoff_id], model_versions=dict(model_versions)
        )
        self._analysis[dropoff_id] = {"expected_kg": expected_kg, "anomaly_score": anomaly_score}

    async def find_review(self, dropoff_id: UUID) -> ReviewRecord | None:
        return self._reviews.get(dropoff_id)

    async def get(self, dropoff_id: UUID) -> DropoffRecord | None:
        return self._dropoffs.get(dropoff_id)

    async def get_by_idempotency_key(
        self,
        shop_id: UUID,
        idempotency_key: str,
    ) -> DropoffRecord | None:
        for record in self._dropoffs.values():
            if record.shop_id == shop_id and record.idempotency_key == idempotency_key:
                return record
        return None

    async def next_code(self) -> str:
        self._code_counter += 1
        return f"D-{self._code_counter:04d}"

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
        record = self._dropoffs.get(dropoff_id)
        if record is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        updated = replace(
            record,
            status=status,
            reasons=reasons,
            decided_at=decided_at,
            payout_bdt=payout_bdt if payout_bdt is not None else record.payout_bdt,
            commission_bdt=commission_bdt if commission_bdt is not None else record.commission_bdt,
        )
        self._dropoffs[dropoff_id] = updated
        return updated

    async def save_shares(
        self,
        dropoff_id: UUID,
        shares: list[BrandShareRecord],
    ) -> None:
        if dropoff_id not in self._dropoffs:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        self._shares[dropoff_id] = list(shares)

    async def save_checks(
        self,
        dropoff_id: UUID,
        checks: list[IntegrityCheckRecord],
    ) -> None:
        if dropoff_id not in self._dropoffs:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        self._checks[dropoff_id] = list(checks)

    async def save_detections(
        self,
        dropoff_id: UUID,
        detections: list[DetectionRecord],
    ) -> None:
        if dropoff_id not in self._dropoffs:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        self._detections.setdefault(dropoff_id, []).extend(detections)

    async def mark_processing(
        self,
        dropoff_id: UUID,
        *,
        agent_thread_id: str | None = None,
    ) -> DropoffRecord:
        record = self._dropoffs.get(dropoff_id)
        if record is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        updated = replace(
            record,
            status=DropoffStatus.PROCESSING,
            agent_thread_id=(
                agent_thread_id if agent_thread_id is not None else record.agent_thread_id
            ),
        )
        self._dropoffs[dropoff_id] = updated
        return updated

    async def add_shop_bin_kg(self, shop_id: UUID, delta_kg: Kg) -> Kg:
        if self._shops is not None:
            shop = self._shops._shops.get(shop_id)
            if shop is None:
                raise NotFoundError(f"Shop not found: {shop_id}")
            new_kg = Kg(shop.bin_current_kg.value + delta_kg.value)
            self._shops._shops[shop_id] = replace(shop, bin_current_kg=new_kg)
            return new_kg
        current = self._shop_bins.get(shop_id, Kg(Decimal("0.000")))
        new_kg = Kg(current.value + delta_kg.value)
        self._shop_bins[shop_id] = new_kg
        return new_kg

    async def save_review(self, review: ReviewRecord) -> ReviewRecord:
        if review.dropoff_id in self._reviews:
            raise ConflictError("This drop-off has already been reviewed.", code="DROPOFF_NOT_HELD")
        self._reviews[review.dropoff_id] = review
        return review

    async def record_retake(
        self,
        dropoff_id: UUID,
        *,
        image: DropoffImageRecord,
        exif_taken_at: datetime | None = None,
    ) -> DropoffRecord:
        record = self._dropoffs.get(dropoff_id)
        if record is None:
            raise NotFoundError(f"Dropoff not found: {dropoff_id}")
        self._images.setdefault(dropoff_id, []).append(image)
        updated = replace(
            record,
            retakes=record.retakes + 1,
            status=DropoffStatus.PROCESSING,
            exif_taken_at=exif_taken_at if exif_taken_at is not None else record.exif_taken_at,
        )
        self._dropoffs[dropoff_id] = updated
        return updated

    def get_images(self, dropoff_id: UUID) -> list[DropoffImageRecord]:
        return list(self._images.get(dropoff_id, []))

    def get_detections(self, dropoff_id: UUID) -> list[DetectionRecord]:
        return [
            d for image in self.get_images(dropoff_id) for d in self._detections.get(image.id, [])
        ]

    def get_analysis(self, dropoff_id: UUID) -> dict[str, Any]:
        return dict(self._analysis.get(dropoff_id, {}))

    def get_shares(self, dropoff_id: UUID) -> list[BrandShareRecord]:
        return list(self._shares.get(dropoff_id, []))

    def get_checks(self, dropoff_id: UUID) -> list[IntegrityCheckRecord]:
        return list(self._checks.get(dropoff_id, []))

    def get_detections(self, dropoff_id: UUID) -> list[DetectionRecord]:
        return list(self._detections.get(dropoff_id, []))

    def get_review(self, dropoff_id: UUID) -> ReviewRecord | None:
        return self._reviews.get(dropoff_id)

    def get_shop_bin_kg(self, shop_id: UUID) -> Kg:
        if self._shops is not None:
            shop = self._shops._shops.get(shop_id)
            if shop is not None:
                return shop.bin_current_kg
        return self._shop_bins.get(shop_id, Kg(Decimal("0.000")))

    def list_all(self) -> list[DropoffRecord]:
        return list(self._dropoffs.values())
