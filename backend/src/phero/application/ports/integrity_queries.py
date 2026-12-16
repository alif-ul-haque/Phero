"""Integrity & fraud-check read-query port for the drop-off agent (FR-INT-01..06, ML-06)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from phero.domain.values import Kg


@dataclass(frozen=True, slots=True)
class ImageHashMatch:
    """Existing drop-off image reference returned for exact SHA-256 and pHash lookups."""

    image_id: UUID
    dropoff_id: UUID
    dropoff_code: str
    sha256: str
    phash_masked: int | None
    created_at: datetime


class IntegrityQueryRepository(Protocol):
    """Read-only queries used by the integrity agent (duplicates, daily cap, velocity)."""

    async def find_image_by_sha256(
        self,
        sha256: str,
        *,
        exclude_dropoff_id: UUID | None = None,
    ) -> ImageHashMatch | None: ...

    async def list_recent_phashes(
        self,
        *,
        since: datetime,
        limit: int = 5000,
        exclude_dropoff_id: UUID | None = None,
    ) -> list[ImageHashMatch]: ...

    async def get_collector_verified_kg_since(
        self,
        collector_id: UUID,
        *,
        since: datetime,
    ) -> Kg: ...

    async def count_collector_dropoffs_since(
        self,
        collector_id: UUID,
        *,
        since: datetime,
    ) -> int: ...

    async def count_shop_dropoffs_since(
        self,
        shop_id: UUID,
        *,
        since: datetime,
    ) -> int: ...
