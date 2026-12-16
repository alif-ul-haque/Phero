"""In-memory fake implementing DropoffRepository."""

from __future__ import annotations

import copy
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from phero.application.ports.dropoffs import (
    BrandShareRecord,
    DropoffImageRecord,
    DropoffRecord,
    IntegrityCheckRecord,
    ReviewRecord,
)
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.values import DropoffStatus, Taka

_DropoffSnapshot = tuple[
    dict[UUID, DropoffRecord],
    dict[UUID, list[DropoffImageRecord]],
    dict[UUID, list[BrandShareRecord]],
    dict[UUID, list[IntegrityCheckRecord]],
    dict[UUID, ReviewRecord],
]


class FakeDropoffRepository:
    """In-memory drop-off store enforcing unique (shop_id, idempotency_key)."""

    def __init__(self) -> None:
        self._dropoffs: dict[UUID, DropoffRecord] = {}
        self._images: dict[UUID, list[DropoffImageRecord]] = {}
        self._shares: dict[UUID, list[BrandShareRecord]] = {}
        self._checks: dict[UUID, list[IntegrityCheckRecord]] = {}
        self._reviews: dict[UUID, ReviewRecord] = {}
        self._code_counter = 1043

    def snapshot(self) -> _DropoffSnapshot:
        return (
            copy.deepcopy(self._dropoffs),
            copy.deepcopy(self._images),
            copy.deepcopy(self._shares),
            copy.deepcopy(self._checks),
            copy.deepcopy(self._reviews),
        )

    def restore(self, snapshot: _DropoffSnapshot) -> None:
        self._dropoffs, self._images, self._shares, self._checks, self._reviews = snapshot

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

    def get_shares(self, dropoff_id: UUID) -> list[BrandShareRecord]:
        return list(self._shares.get(dropoff_id, []))

    def get_checks(self, dropoff_id: UUID) -> list[IntegrityCheckRecord]:
        return list(self._checks.get(dropoff_id, []))

    def get_review(self, dropoff_id: UUID) -> ReviewRecord | None:
        return self._reviews.get(dropoff_id)

    def list_all(self) -> list[DropoffRecord]:
        return list(self._dropoffs.values())
