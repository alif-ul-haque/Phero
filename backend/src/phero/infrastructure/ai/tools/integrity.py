"""The fraud checks of one drop-off: collects the facts, the domain rules judge them (ML-06)."""

from __future__ import annotations

import asyncio

from phero.application.ports.integrity import History, IntegrityHistory
from phero.application.ports.ml import IntegrityContext, IntegrityReport
from phero.application.ports.network import CollectorRepository, ShopRepository
from phero.application.ports.storage import ObjectStorage
from phero.domain.errors import NotFoundError
from phero.domain.model.verification import CheckResult
from phero.domain.services.integrity import (
    IntegrityLimits,
    check_comparable,
    check_daily_cap,
    check_gps,
    check_photo_age,
    check_same_photo,
    check_similar_photo,
    check_velocity,
    day_start,
    distance_m,
)
from phero.domain.values import GeoPoint
from phero.infrastructure.ai.tools.mat import (
    Fingerprint,
    decode_photo,
    find_mat,
    fingerprint,
    hash_distance,
)


class RuleIntegrityChecker:
    """Any failure is raised, never hidden: the agent then holds the drop-off for a person."""

    def __init__(
        self,
        *,
        storage: ObjectStorage,
        history: IntegrityHistory,
        shop_repo: ShopRepository,
        collector_repo: CollectorRepository,
        limits: IntegrityLimits,
    ) -> None:
        self._storage = storage
        self._history = history
        self._shop_repo = shop_repo
        self._collector_repo = collector_repo
        self._limits = limits

    async def check(self, ctx: IntegrityContext) -> IntegrityReport:
        shop = await self._shop_repo.get(ctx.shop_id)
        collector = await self._collector_repo.get(ctx.collector_id)
        if shop is None or collector is None:
            raise NotFoundError("The shop or the collector of this drop-off does not exist.")

        photo = await self._fingerprint(ctx.mat_image.storage_key)
        comparable = check_comparable(photo.covered if photo else None, self._limits)
        if comparable.is_raised:
            photo = None
        history = await self._history.load(
            ctx,
            photo_hashes=photo.turns if photo else (),
            day_start=day_start(ctx.received_at),
        )
        metres = distance_m(ctx.gps, GeoPoint(shop.lat, shop.lng)) if ctx.gps else None

        checks = [check_same_photo(history.same_photo), comparable]
        if photo is not None:
            checks.append(await self._check_similar(photo, history))
        checks += [
            check_gps(metres, self._limits),
            check_daily_cap(history.collector_kg_today, ctx.typed_kg, collector.daily_cap_kg),
            *check_velocity(
                history.collector_dropoffs_today + 1,
                history.shop_dropoffs_last_hour + 1,
                self._limits,
            ),
            check_photo_age(ctx.exif_taken_at, history.photo_received_at, self._limits),
        ]
        return IntegrityReport(
            checks=tuple(checks),
            photo_hash=photo.value if photo else None,
            gps_distance_m=round(metres, 1) if metres is not None else None,
        )

    async def _check_similar(self, photo: Fingerprint, history: History) -> CheckResult:
        matches = []
        if history.nearest_photo is not None:
            matches.append((history.nearest_photo.distance, history.nearest_photo.dropoff_code))
        # The same pile sent twice at once: the other one has no stored fingerprint yet.
        for other in history.photos_in_progress:
            theirs = await self._fingerprint(other.storage_key)
            if theirs is not None:
                nearest = min(hash_distance(turn, theirs.value) for turn in photo.turns)
                matches.append((nearest, other.dropoff_code))
        distance, code = min(matches, default=(None, None))
        return check_similar_photo(distance, code, self._limits)

    async def _fingerprint(self, storage_key: str) -> Fingerprint | None:
        """None when the mat is not found, because then there is nothing safe to compare."""
        return await asyncio.to_thread(_take_fingerprint, await self._storage.get(storage_key))


def _take_fingerprint(data: bytes) -> Fingerprint | None:
    photo = decode_photo(data)
    corners = find_mat(photo)
    return fingerprint(photo, corners) if corners is not None else None
