"""Scripted history for the fraud checks; the real lookups are tested on PostgreSQL."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from phero.application.ports.integrity import History
from phero.application.ports.ml import IntegrityContext


class FakeIntegrityHistory:
    def __init__(self, **facts: Any) -> None:
        self._facts = {"photo_received_at": datetime.now(UTC), **facts}
        self.photo_hashes: Sequence[int] = ()
        self.day_start: datetime | None = None

    async def load(
        self, ctx: IntegrityContext, *, photo_hashes: Sequence[int], day_start: datetime
    ) -> History:
        self.photo_hashes, self.day_start = photo_hashes, day_start
        return History(**self._facts)
