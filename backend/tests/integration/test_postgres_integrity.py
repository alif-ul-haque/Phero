"""Fraud checks on a real PostgreSQL, from upload to decision (ML-06, AT-02, AT-03).

Needs a migrated database in PHERO_TEST_DATABASE_URL, see test_postgres_uow_and_ledger.py.
"""

from __future__ import annotations

import asyncio
import os
import random
from collections.abc import AsyncIterator, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import numpy as np
import pytest
from sqlalchemy import select, update

from phero.application.ports.integrity import History
from phero.application.ports.ml import ImageRef, IntegrityContext
from phero.container import Container
from phero.domain.services.integrity import day_start
from phero.domain.values import DropoffStatus, GeoPoint, Kg
from phero.infrastructure.db.orm import DropoffImageOrm, DropoffOrm, IntegrityCheckOrm
from phero.infrastructure.db.repositories.integrity import SqlAlchemyIntegrityHistory
from phero.infrastructure.db.seed import seed_database
from tests.agents.photos import photograph, pile
from tests.integration.server import (
    People,
    Sessions,
    new_people,
    read,
    start_server,
    store_photo,
    upload,
)

TEST_DB_URL = os.environ.get("PHERO_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not TEST_DB_URL, reason="Set PHERO_TEST_DATABASE_URL to run")

PAID, HELD, BLOCKED = DropoffStatus.PAID, DropoffStatus.HELD, DropoffStatus.BLOCKED
CAUGHT = (BLOCKED, HELD)


@pytest.fixture
async def server(sessions: Sessions) -> AsyncIterator[Container]:
    async with sessions() as session:
        await seed_database(session, historical_dropoffs=5)
    container = start_server(TEST_DB_URL, models_ready=True)
    yield container
    await container.shutdown()


@pytest.fixture
def seed() -> int:
    """A pile that no earlier test run has left in the database."""
    return random.SystemRandom().randrange(2**32)


async def _checks(sessions: Sessions, dropoff_id: UUID) -> dict[str, IntegrityCheckOrm]:
    async with sessions() as session:
        rows = await session.scalars(
            select(IntegrityCheckOrm).where(IntegrityCheckOrm.dropoff_id == dropoff_id)
        )
        return {r.code: r for r in rows if r.result != "pass"}


async def test_at02_same_file_at_another_shop_is_blocked(
    server: Container, sessions: Sessions, seed: int
) -> None:
    photo = photograph(pile(seed), shot=1)
    first = await upload(server, await new_people(sessions), photo, gps_lat=23.807, gps_lng=90.3687)
    await server.pipeline.start(first)
    paid = await read(server, first)
    assert paid.status is PAID
    assert paid.gps_distance_m == pytest.approx(11, abs=2)

    again = await upload(server, await new_people(sessions), photo)
    await server.pipeline.start(again)
    blocked = await read(server, again)
    assert (blocked.status, blocked.payout_bdt) == (BLOCKED, None)
    assert blocked.reasons == ("DUP_EXACT", "DUP_NEAR")
    checks = await _checks(sessions, again)
    assert checks["DUP_EXACT"].detail == checks["DUP_NEAR"].detail == {"matches": paid.code}
    assert checks["DUP_NEAR"].value == "0"


async def test_at03_same_pile_from_another_angle_is_caught(
    server: Container, sessions: Sessions, seed: int
) -> None:
    first = await upload(server, await new_people(sessions), photograph(pile(seed), shot=1))
    await server.pipeline.start(first)
    turned_phone = np.rot90(photograph(pile(seed), shot=2))
    again = await upload(server, await new_people(sessions), turned_phone)
    await server.pipeline.start(again)
    other_pile = await upload(
        server, await new_people(sessions), photograph(pile(seed + 1), shot=3)
    )
    await server.pipeline.start(other_pile)

    assert (await read(server, first)).status is PAID
    assert (await read(server, other_pile)).status is PAID
    caught = await read(server, again)
    assert caught.status in CAUGHT
    assert caught.reasons in (("DUP_NEAR",), ("SIMILAR_PHOTO",))


async def test_same_pile_sent_twice_at_once_is_paid_once(
    server: Container, sessions: Sessions, seed: int
) -> None:
    uploads = [
        await upload(server, await new_people(sessions), photograph(pile(seed), shot=shot))
        for shot in (1, 2, 3)
    ]
    # The last one first: the result must not depend on which run is faster.
    await asyncio.gather(*(server.pipeline.start(d) for d in reversed(uploads)))
    statuses = [(await read(server, d)).status for d in uploads]
    assert statuses[0] is PAID
    assert all(s in CAUGHT for s in statuses[1:])


async def test_pile_that_an_admin_paid_later_is_not_paid_again_for_the_first_upload(
    server: Container, sessions: Sessions, seed: int
) -> None:
    """The first upload got stuck, e.g. the server stopped, and runs after the second was paid."""
    stuck = await upload(server, await new_people(sessions), photograph(pile(seed), shot=1))
    later = await upload(server, await new_people(sessions), photograph(pile(seed), shot=2))
    await server.pipeline.start(later)
    assert (await read(server, later)).status in CAUGHT
    async with sessions() as session:
        await session.execute(
            update(DropoffOrm).where(DropoffOrm.id == later).values(status="paid")
        )
        await session.commit()
    await server.pipeline.start(stuck)
    assert (await read(server, stuck)).status in CAUGHT


async def test_photo_paid_in_the_meantime_cannot_be_used_for_a_retake(
    server: Container, sessions: Sessions, seed: int
) -> None:
    blurred = np.full((1200, 1600, 3), 200, np.uint8)
    waiting = await upload(server, await new_people(sessions), blurred)
    await server.pipeline.start(waiting)
    assert (await read(server, waiting)).status is DropoffStatus.RETAKE_REQUESTED

    paid = await upload(server, await new_people(sessions), photograph(pile(seed), shot=1))
    await server.pipeline.start(paid)
    assert (await read(server, paid)).status is PAID

    image = await store_photo(server, waiting, photograph(pile(seed), shot=2), attempt=1)
    async with server.uow_factory() as uow:
        await uow.dropoffs.record_retake(waiting, image=image)
        await uow.commit()
    await server.pipeline.resume(
        waiting,
        {
            "kind": "retake",
            "attempt": 1,
            "mat_image": {"storage_key": image.storage_key, "sha256": image.sha256},
            "exif_taken_at": None,
        },
    )
    caught = await read(server, waiting)
    assert caught.status in CAUGHT
    assert "CHECK_ERROR" not in caught.reasons


async def test_good_retake_is_paid(server: Container, sessions: Sessions, seed: int) -> None:
    """After a pause the checks still know the shop and the collector."""
    blurred = np.full((1200, 1600, 3), 200, np.uint8)
    old = datetime.now(UTC) - timedelta(hours=3)
    dropoff = await upload(
        server, await new_people(sessions), blurred, received_at=old, exif_taken_at=old
    )
    await server.pipeline.start(dropoff)
    image = await store_photo(server, dropoff, photograph(pile(seed), shot=1), attempt=1)
    async with server.uow_factory() as uow:
        await uow.dropoffs.record_retake(dropoff, image=image)
        await uow.commit()
    await server.pipeline.resume(
        dropoff,
        {"mat_image": {"storage_key": image.storage_key, "sha256": image.sha256}},
    )
    paid = await read(server, dropoff)
    assert (paid.status, paid.exif_taken_at) == (PAID, None)


async def test_only_mat_photos_are_compared(
    server: Container, sessions: Sessions, seed: int
) -> None:
    """The scale photo may show the same empty scale every time."""
    photo = photograph(pile(seed), shot=1)
    earlier = await upload(server, await new_people(sessions), photograph(pile(seed + 1), shot=1))
    scale = replace(await store_photo(server, earlier, photo, attempt=7), kind="scale")
    async with server.uow_factory() as uow:
        await uow.dropoffs.add_images(earlier, [scale])
        await uow.commit()
    new = await upload(server, await new_people(sessions), photo)
    await server.pipeline.start(new)
    assert (await read(server, new)).status is PAID


async def test_accepted_kg_is_added_to_the_bin_of_the_shop(
    server: Container, sessions: Sessions, seed: int
) -> None:
    people = await new_people(sessions)
    for number in (0, 1):
        photo = photograph(pile(seed + number), shot=1)
        await server.pipeline.start(await upload(server, people, photo))
    copied = await upload(server, people, photograph(pile(seed), shot=2))
    await server.pipeline.start(copied)
    assert (await read(server, copied)).status in CAUGHT
    shop = await server.shop_repo.get(people.shop_id)
    assert shop is not None and shop.bin_current_kg == Kg(Decimal("4.000"))


# ---------------------------------------------------------------------- limits of the day

NOON = datetime(2026, 3, 10, 6, 0, tzinfo=UTC)  # 12:00 in Dhaka, far from other test data
BLANK = np.zeros((8, 8, 3), np.uint8)


async def _history(
    server: Container, sessions: Sessions, people: People, *, photo_hashes: Sequence[int] = ()
) -> History:
    """What is known about the past for a new drop-off of these people at noon."""
    dropoff_id = await upload(server, people, BLANK, received_at=NOON)
    key = f"dropoffs/{dropoff_id}/mat_0.jpg"
    return await SqlAlchemyIntegrityHistory(sessions).load(
        IntegrityContext(
            dropoff_id=dropoff_id,
            shop_id=people.shop_id,
            collector_id=people.collector_id,
            typed_kg=Kg(Decimal("2")),
            mat_image=ImageRef(key, "not used"),
            scale_image=None,
            gps=GeoPoint(23.8, 90.3),
            received_at=NOON,
            exif_taken_at=None,
            items_on_mat=1,
        ),
        photo_hashes=photo_hashes,
        day_start=day_start(NOON),
    )


async def _past(server: Container, people: People, at: datetime, **changes: Any) -> None:
    await upload(server, people, BLANK, received_at=at, **changes)


async def test_only_verified_kg_of_the_same_dhaka_day_counts_for_the_cap(
    server: Container, sessions: Sessions
) -> None:
    people, other = await new_people(sessions), await new_people(sessions)
    hour, midnight = timedelta(hours=1), day_start(NOON)

    def kg(value: str) -> Kg:
        return Kg(Decimal(value))

    await _past(server, people, NOON - hour, typed_kg=kg("1"), status=DropoffStatus.PAID)
    await _past(server, people, NOON - hour, typed_kg=kg("2"), status=DropoffStatus.APPROVED)
    await _past(server, people, NOON - hour, typed_kg=kg("4"), status=DropoffStatus.PAYOUT_FAILED)
    await _past(server, people, midnight, typed_kg=kg("8"), status=DropoffStatus.PAID)
    # Still being checked: only the one that came first counts, or they would block each other.
    await _past(server, people, NOON - hour, typed_kg=kg("16"), status=DropoffStatus.PROCESSING)
    await _past(server, people, NOON + hour, typed_kg=kg("25"), status=DropoffStatus.PROCESSING)
    counted = Decimal("31")

    for status in (DropoffStatus.HELD, DropoffStatus.BLOCKED, DropoffStatus.REJECTED):
        await _past(server, people, NOON - hour, typed_kg=kg("25"), status=status)
    yesterday, tomorrow = midnight - timedelta(seconds=1), midnight + timedelta(days=1)
    await _past(server, people, yesterday, typed_kg=kg("25"), status=DropoffStatus.PAID)
    await _past(server, people, tomorrow, typed_kg=kg("25"), status=DropoffStatus.PAID)
    await _past(server, other, NOON - hour, typed_kg=kg("25"), status=DropoffStatus.PAID)

    history = await _history(server, sessions, people)
    assert history.collector_kg_today == counted
    assert history.collector_dropoffs_today == 8


async def test_shop_count_covers_only_the_last_hour(server: Container, sessions: Sessions) -> None:
    people, other = await new_people(sessions), await new_people(sessions)
    for minutes in (1, 30, 59, 60, 90, -5):
        await _past(server, people, NOON - timedelta(minutes=minutes))
    await _past(server, other, NOON - timedelta(minutes=1))
    assert (await _history(server, sessions, people)).shop_dropoffs_last_hour == 3


async def test_nearest_photo_uses_all_64_bits_and_every_direction(
    server: Container, sessions: Sessions
) -> None:
    people = await new_people(sessions)
    earlier = await upload(server, people, BLANK)
    stored = random.SystemRandom().randrange(-(2**63), 0)
    async with sessions() as session:
        await session.execute(
            update(DropoffImageOrm)
            .where(DropoffImageOrm.dropoff_id == earlier)
            .values(phash_masked=stored)
        )
        await session.commit()
    turns = (~stored, stored ^ 0b111 ^ -(2**63), ~stored ^ 1, ~stored ^ 2)
    history = await _history(server, sessions, people, photo_hashes=turns)
    assert history.nearest_photo is not None
    assert history.nearest_photo.distance == 4
    assert history.nearest_photo.dropoff_code == (await read(server, earlier)).code
