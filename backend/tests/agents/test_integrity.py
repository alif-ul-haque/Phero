"""The fraud checks together, and what the agent does with them (ML-06, AT-02..AT-04)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from phero.application.ports.integrity import PhotoInProgress, PhotoMatch
from phero.application.ports.ml import ImageRef, IntegrityContext, IntegrityReport
from phero.config import Settings
from phero.domain.errors import NotFoundError
from phero.domain.model.verification import CheckOutcome
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.integrity import IntegrityLimits
from phero.domain.values import DropoffStatus, GeoPoint, Kg
from phero.infrastructure.ai.tools.integrity import RuleIntegrityChecker
from tests.agents.photos import jpeg, mat_photo, photograph, pile
from tests.agents.world import BLURRED, GOOD, World
from tests.fakes.auth import DEMO_SHOP_ID
from tests.fakes.integrity import FakeIntegrityHistory
from tests.fakes.ml import FakeQualityGate
from tests.fakes.network import DEMO_COLLECTOR_ID, FakeCollectorRepository, FakeShopRepository
from tests.fakes.storage import FakeObjectStorage

NOW = datetime(2026, 12, 16, 6, 0, tzinfo=UTC)
AT_THE_SHOP = GeoPoint(23.8070, 90.3688)
NEW_PHOTO, OTHER_PHOTO = "mat_0.jpg", "other.jpg"


def _checker(
    history: FakeIntegrityHistory, storage: FakeObjectStorage | None = None
) -> RuleIntegrityChecker:
    settings = Settings(app_env="test")
    return RuleIntegrityChecker(
        storage=storage or FakeObjectStorage(),
        history=history,
        shop_repo=FakeShopRepository.with_demo_shop(),
        collector_repo=FakeCollectorRepository.with_demo_collector(),
        limits=IntegrityLimits(
            phash_block_max=settings.phash_block_max,
            phash_hold_max=settings.phash_hold_max,
            gps_radius_m=settings.gps_radius_m,
            velocity_collector_day=settings.velocity_collector_day,
            velocity_shop_hour=settings.velocity_shop_hour,
            exif_max_skew=timedelta(minutes=settings.exif_max_skew_min),
            mat_min_covered=settings.mat_min_covered,
        ),
    )


async def _storage(new: bytes, other: bytes | None = None) -> FakeObjectStorage:
    storage = FakeObjectStorage()
    await storage.put(NEW_PHOTO, new, "image/jpeg")
    if other is not None:
        await storage.put(OTHER_PHOTO, other, "image/jpeg")
    return storage


def _context(**changes: object) -> IntegrityContext:
    facts: dict[str, object] = {
        "dropoff_id": uuid4(),
        "shop_id": DEMO_SHOP_ID,
        "collector_id": DEMO_COLLECTOR_ID,
        "typed_kg": Kg(Decimal("2")),
        "mat_image": ImageRef(NEW_PHOTO, "a" * 64),
        "scale_image": None,
        "gps": AT_THE_SHOP,
        "received_at": NOW,
        "exif_taken_at": NOW - timedelta(minutes=1),
        "items_on_mat": 40,
    }
    return IntegrityContext(**{**facts, **changes})  # type: ignore[arg-type]


def _raised(report: IntegrityReport) -> set[ReasonCode]:
    return {c.code for c in report.checks if c.is_raised}


async def test_honest_dropoff_passes_and_every_check_is_listed() -> None:
    history = FakeIntegrityHistory(photo_received_at=NOW)
    report = await _checker(history, await _storage(jpeg(photograph(pile(1), shot=1)))).check(
        _context()
    )
    assert {c.code for c in report.checks} == {
        ReasonCode.DUP_EXACT,
        ReasonCode.DUP_NEAR,
        ReasonCode.QUALITY_NO_MAT,
        ReasonCode.GPS_FAR,
        ReasonCode.OVER_DAILY_CAP,
        ReasonCode.VELOCITY_COLLECTOR,
        ReasonCode.VELOCITY_SHOP,
        ReasonCode.EXIF_TIME_SKEW,
    }
    assert all(c.outcome is CheckOutcome.PASS for c in report.checks)
    assert report.gps_distance_m == pytest.approx(15, abs=2)
    assert report.photo_hash == history.photo_hashes[0]
    assert len(set(history.photo_hashes)) == 4
    assert history.day_start == datetime(2026, 12, 15, 18, 0, tzinfo=UTC)


async def test_all_fraud_signs_are_reported_together() -> None:
    history = FakeIntegrityHistory(
        photo_received_at=NOW,
        same_photo="D-1001",
        nearest_photo=PhotoMatch("D-1002", 9),
        collector_kg_today=Decimal("13.5"),
        collector_dropoffs_today=5,
        shop_dropoffs_last_hour=20,
    )
    report = await _checker(history, await _storage(jpeg(photograph(pile(1), shot=1)))).check(
        _context(gps=GeoPoint(23.75, 90.39), exif_taken_at=NOW - timedelta(days=1))
    )
    assert _raised(report) == {
        ReasonCode.DUP_EXACT,
        ReasonCode.SIMILAR_PHOTO,
        ReasonCode.GPS_FAR,
        ReasonCode.OVER_DAILY_CAP,
        ReasonCode.VELOCITY_COLLECTOR,
        ReasonCode.VELOCITY_SHOP,
        ReasonCode.EXIF_TIME_SKEW,
    }
    assert [c.matches for c in report.checks if c.matches] == ["D-1001", "D-1002"]


async def test_missing_location_and_time_only_warn() -> None:
    history = FakeIntegrityHistory(photo_received_at=NOW)
    report = await _checker(history, await _storage(jpeg(photograph(pile(1), shot=1)))).check(
        _context(gps=None, exif_taken_at=None)
    )
    warnings = {c.code for c in report.checks if c.outcome is CheckOutcome.WARN}
    assert warnings == _raised(report) == {ReasonCode.GPS_MISSING, ReasonCode.EXIF_MISSING}
    assert report.gps_distance_m is None


@pytest.mark.parametrize(
    ("photo", "code"),
    [
        (mat_photo(), ReasonCode.QUALITY_NO_MAT),
        (photograph(pile(5, items=1), shot=1), ReasonCode.QUALITY_TOO_FEW_ITEMS),
    ],
)
async def test_photo_that_cannot_be_compared_is_held_and_not_stored(
    photo: object, code: ReasonCode
) -> None:
    history = FakeIntegrityHistory(photo_received_at=NOW, nearest_photo=PhotoMatch("D-1002", 0))
    report = await _checker(history, await _storage(jpeg(photo))).check(_context())  # type: ignore[arg-type]
    assert _raised(report) == {code}
    assert report.photo_hash is None
    assert history.photo_hashes == ()


async def test_same_pile_sent_twice_at_the_same_moment_is_caught() -> None:
    """The earlier drop-off is still being checked, so no fingerprint of it is stored yet."""
    storage = await _storage(
        jpeg(photograph(pile(1), shot=1)), other=jpeg(photograph(pile(1), shot=2))
    )
    running = (PhotoInProgress("D-1002", OTHER_PHOTO),)
    history = FakeIntegrityHistory(
        photo_received_at=NOW,
        nearest_photo=PhotoMatch("D-0007", 30),
        photos_in_progress=running,
    )
    report = await _checker(history, storage).check(_context())
    caught = next(c for c in report.checks if c.matches)
    assert caught.code in {ReasonCode.DUP_NEAR, ReasonCode.SIMILAR_PHOTO}
    assert caught.matches == "D-1002"


async def test_another_pile_at_the_same_moment_is_fine() -> None:
    storage = await _storage(
        jpeg(photograph(pile(1), shot=1)), other=jpeg(photograph(pile(2), shot=2))
    )
    running = (PhotoInProgress("D-1002", OTHER_PHOTO),)
    history = FakeIntegrityHistory(photo_received_at=NOW, photos_in_progress=running)
    assert not _raised(await _checker(history, storage).check(_context()))


async def test_failures_are_raised_so_the_agent_can_hold() -> None:
    history = FakeIntegrityHistory()
    with pytest.raises(NotFoundError):
        await _checker(history).check(_context())
    with pytest.raises(NotFoundError):
        await _checker(history).check(_context(shop_id=uuid4()))
    with pytest.raises(NotFoundError):
        await _checker(history).check(_context(collector_id=uuid4()))


# ---------------------------------------------------------------------- inside the real agent


async def _world(history: FakeIntegrityHistory, **options: object) -> World:
    storage = await _storage(jpeg(photograph(pile(1), shot=1)))
    await storage.put("mat_1.jpg", jpeg(photograph(pile(1), shot=2)), "image/jpeg")
    return World(integrity=_checker(history, storage), **options)  # type: ignore[arg-type]


async def test_honest_dropoff_is_paid_and_its_fingerprint_is_stored() -> None:
    world = await _world(FakeIntegrityHistory(), gps=AT_THE_SHOP)
    await world.submit()
    assert await world.status() is DropoffStatus.PAID
    mat = next(i for i in await world.dropoffs.list_images(world.dropoff_id) if i.kind == "mat")
    assert mat.phash_masked is not None
    assert world.dropoffs.get_shop_bin_kg(DEMO_SHOP_ID) == Kg(Decimal("2"))
    distance = (await world.record()).gps_distance_m
    assert distance == pytest.approx(15, abs=2)


async def test_at02_same_photo_again_is_blocked_and_never_paid() -> None:
    world = await _world(FakeIntegrityHistory(same_photo="D-0007"))
    await world.submit()
    record = await world.record()
    assert (record.status, record.reasons) == (DropoffStatus.BLOCKED, ("DUP_EXACT",))
    assert world.provider.calls == []
    check = next(c for c in world.dropoffs.get_checks(world.dropoff_id) if c.code == "DUP_EXACT")
    assert check.detail == {"matches": "D-0007"}


@pytest.mark.parametrize(
    ("distance", "status", "reason"),
    [(4, DropoffStatus.BLOCKED, "DUP_NEAR"), (10, DropoffStatus.HELD, "SIMILAR_PHOTO")],
)
async def test_at03_same_pile_again_is_blocked_or_held(
    distance: int, status: DropoffStatus, reason: str
) -> None:
    world = await _world(FakeIntegrityHistory(nearest_photo=PhotoMatch("D-0007", distance)))
    await world.submit()
    record = await world.record()
    assert (record.status, record.reasons) == (status, (reason,))
    assert world.provider.calls == []


async def test_at04_25_kg_for_a_small_bag_is_held_then_paid_once_after_approval() -> None:
    world = await _world(FakeIntegrityHistory(), typed_kg="25.0", all_items_on_mat=True)
    await world.submit()
    record = await world.record()
    assert record.status is DropoffStatus.HELD
    assert set(record.reasons) == {"WEIGHT_IMPLAUSIBLE", "OVER_DAILY_CAP"}
    await world.review("approve")
    assert await world.status() is DropoffStatus.PAID
    assert world.provider.paid_count == 1


async def test_time_of_the_old_photo_is_not_used_for_the_new_one() -> None:
    """The collector comes back with a new photo after an hour; its time is unknown."""
    now = datetime.now(UTC)
    world = await _world(
        FakeIntegrityHistory(photo_received_at=now + timedelta(hours=1)),
        quality=FakeQualityGate(BLURRED, GOOD),
        exif_taken_at=now,
    )
    await world.submit()
    await world.retake(1)
    assert await world.status() is DropoffStatus.PAID
