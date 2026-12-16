"""In-memory fake implementing IntegrityQueryRepository over FakeDropoffRepository."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from phero.application.ports.integrity_queries import ImageHashMatch
from phero.domain.values import DropoffStatus, Kg
from tests.fakes.dropoffs import FakeDropoffRepository


class FakeIntegrityQueryRepository:
    """In-memory fraud-check query repository reading live state from FakeDropoffRepository."""

    def __init__(self, dropoffs: FakeDropoffRepository) -> None:
        self._dropoffs = dropoffs

    async def find_image_by_sha256(
        self,
        sha256: str,
        *,
        exclude_dropoff_id: UUID | None = None,
    ) -> ImageHashMatch | None:
        matches: list[ImageHashMatch] = []
        for dropoff in self._dropoffs.list_all():
            if exclude_dropoff_id is not None and dropoff.id == exclude_dropoff_id:
                continue
            for img in self._dropoffs.get_images(dropoff.id):
                if img.sha256 == sha256:
                    matches.append(
                        ImageHashMatch(
                            image_id=img.id,
                            dropoff_id=dropoff.id,
                            dropoff_code=dropoff.code,
                            sha256=img.sha256,
                            phash_masked=img.phash_masked,
                            created_at=dropoff.received_at,
                        )
                    )
        if not matches:
            return None
        matches.sort(key=lambda m: m.created_at)
        return matches[0]

    async def list_recent_phashes(
        self,
        *,
        since: datetime,
        limit: int = 5000,
        exclude_dropoff_id: UUID | None = None,
    ) -> list[ImageHashMatch]:
        matches: list[ImageHashMatch] = []
        for dropoff in self._dropoffs.list_all():
            if exclude_dropoff_id is not None and dropoff.id == exclude_dropoff_id:
                continue
            if dropoff.received_at < since:
                continue
            for img in self._dropoffs.get_images(dropoff.id):
                if img.phash_masked is not None:
                    matches.append(
                        ImageHashMatch(
                            image_id=img.id,
                            dropoff_id=dropoff.id,
                            dropoff_code=dropoff.code,
                            sha256=img.sha256,
                            phash_masked=img.phash_masked,
                            created_at=dropoff.received_at,
                        )
                    )
        matches.sort(key=lambda m: m.created_at, reverse=True)
        return matches[:limit]

    async def get_collector_verified_kg_since(
        self,
        collector_id: UUID,
        *,
        since: datetime,
    ) -> Kg:
        total = sum(
            (
                d.typed_kg.value
                for d in self._dropoffs.list_all()
                if d.collector_id == collector_id
                and d.status in (DropoffStatus.APPROVED, DropoffStatus.PAID)
                and d.decided_at is not None
                and d.decided_at >= since
            ),
            Decimal("0.000"),
        )
        return Kg(total)

    async def count_collector_dropoffs_since(
        self,
        collector_id: UUID,
        *,
        since: datetime,
    ) -> int:
        return sum(
            1
            for d in self._dropoffs.list_all()
            if d.collector_id == collector_id and d.received_at >= since
        )

    async def count_shop_dropoffs_since(
        self,
        shop_id: UUID,
        *,
        since: datetime,
    ) -> int:
        return sum(
            1 for d in self._dropoffs.list_all() if d.shop_id == shop_id and d.received_at >= since
        )
