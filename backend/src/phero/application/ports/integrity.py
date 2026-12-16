"""Port for what the fraud checks need to know about earlier drop-offs (FR-INT)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from phero.application.ports.ml import IntegrityContext


@dataclass(frozen=True, slots=True)
class PhotoMatch:
    """The earlier mat photo that looks most like the new one."""

    dropoff_code: str
    distance: int


@dataclass(frozen=True, slots=True)
class PhotoInProgress:
    """An earlier mat photo that is still being checked, so its fingerprint is not stored yet."""

    dropoff_code: str
    storage_key: str


@dataclass(frozen=True, slots=True)
class History:
    """Facts about other drop-offs. The counts leave out the one being checked."""

    photo_received_at: datetime
    same_photo: str | None = None
    nearest_photo: PhotoMatch | None = None
    photos_in_progress: tuple[PhotoInProgress, ...] = ()
    collector_kg_today: Decimal = Decimal(0)
    collector_dropoffs_today: int = 0
    shop_dropoffs_last_hour: int = 0


class IntegrityHistory(Protocol):
    """Reads the history of photos, the collector and the shop."""

    async def load(
        self, ctx: IntegrityContext, *, photo_hashes: Sequence[int], day_start: datetime
    ) -> History:
        """`photo_hashes` holds the same photo turned in all four directions."""
        ...
