"""The drop-off agent on a real PostgreSQL: memory, locks, progress and evidence (AG-03).

Needs a migrated database in PHERO_TEST_DATABASE_URL, see test_postgres_uow_and_ledger.py.
"""

from __future__ import annotations

import os
from collections import Counter
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from phero.container import Container
from phero.domain.model.verification import DetectorClass
from phero.domain.values import DropoffStatus, LedgerEventType
from phero.infrastructure.ai.agent.executor import DropoffAgentExecutor
from phero.infrastructure.ai.tools.brand_names import SqlBrandNames
from phero.infrastructure.ai.tools.weights import SqlWeightTableSource
from phero.infrastructure.db.orm import (
    AgentRunOrm,
    AgentStepOrm,
    DetectionOrm,
    DropoffImageOrm,
    DropoffOrm,
    SkuOrm,
    UserOrm,
)
from phero.infrastructure.db.run_lock import PostgresRunLock
from phero.infrastructure.db.seed import SeedPlan, seed_database
from phero.infrastructure.db.session import create_engine
from tests.agents.photos import photograph, pile
from tests.agents.world import MAT_ITEMS, brand
from tests.fakes.ml import FakeBrandRecognizer, FakeDetector, FakeScaleReader
from tests.integration.server import (
    Sessions,
    new_people,
    start_server,
    upload,
)

TEST_DB_URL = os.environ.get("PHERO_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not TEST_DB_URL, reason="Set PHERO_TEST_DATABASE_URL to run")


@pytest.fixture
async def seed(sessions: Sessions) -> SeedPlan:
    async with sessions() as session:
        return await seed_database(session, historical_dropoffs=5)


def _server() -> Container:
    return start_server(TEST_DB_URL)


async def _upload(server: Container, sessions: Sessions) -> UUID:
    """A pile that was never seen before, from a new collector: no fraud check objects to it."""
    photo = photograph(pile(uuid4().int % 2**32), shot=1)
    return await upload(server, await new_people(sessions), photo)


async def _status(server: Container, dropoff_id: UUID) -> DropoffStatus:
    async with server.uow_factory() as uow:
        record = await uow.dropoffs.get(dropoff_id)
        assert record is not None
        return record.status


async def _steps(server: Container, dropoff_id: UUID) -> Counter[str]:
    return Counter(s.node for s in await server.telemetry_repo.list_steps_for_dropoff(dropoff_id))


async def test_held_dropoff_survives_a_server_restart(sessions: Sessions, seed: SeedPlan) -> None:
    server = _server()
    dropoff_id = await _upload(server, sessions)
    await server.pipeline.start(dropoff_id)

    # The photo and fraud checks are real. The models are not ready, so a person has to decide.
    async with server.uow_factory() as uow:
        held = await uow.dropoffs.get(dropoff_id)
    assert held is not None
    assert held.status is DropoffStatus.HELD
    assert held.reasons == ("MODEL_ERROR",)
    assert (await _steps(server, dropoff_id))["detect"] == 1
    await server.shutdown()

    server = _server()
    async with sessions() as session:
        admin = await session.scalar(select(UserOrm.id).where(UserOrm.role == "admin").limit(1))
    assert admin is not None
    review = await server.review_dropoff_use_case().execute(
        dropoff_id=dropoff_id, reviewer_id=admin, decision="approve", note="Checked by hand"
    )
    await server.pipeline.resume(dropoff_id, review.resume_payload)
    await server.pipeline.resume(dropoff_id, review.resume_payload)

    assert await _status(server, dropoff_id) is DropoffStatus.PAID
    steps = await _steps(server, dropoff_id)
    assert (steps["detect"], steps["payout"], steps["notify"]) == (1, 1, 1)
    async with server.uow_factory() as uow:
        for event in (
            LedgerEventType.DROPOFF_HELD,
            LedgerEventType.REVIEW_DECIDED,
            LedgerEventType.DROPOFF_ACCEPTED,
            LedgerEventType.PAYOUT_SENT,
        ):
            assert await uow.ledger.has_event(dropoff_id, event)
        assert (await uow.ledger.verify()).ok
    async with sessions() as session:
        runs = await session.execute(
            select(AgentRunOrm.status, AgentRunOrm.outcome)
            .where(AgentRunOrm.entity_id == dropoff_id)
            .order_by(AgentRunOrm.started_at)
        )
        assert [tuple(r) for r in runs] == [("paused", "held"), ("finished", "paid")]
    since = datetime.now(UTC) - timedelta(hours=1)
    timed = await server.telemetry_repo.latency_by_node(graph="dropoff", since=since)
    assert {"detect", "payout"} <= {row.node for row in timed}
    assert all(row.runs >= 1 and 0 <= row.median_ms <= row.p95_ms for row in timed)
    assert await server.telemetry_repo.latency_by_node(graph="other", since=since) == []
    await server.shutdown()


async def test_decision_lost_in_a_crash_is_found_by_the_sweeper(
    sessions: Sessions, seed: SeedPlan
) -> None:
    server = _server()
    dropoff_id = await _upload(server, sessions)
    await server.pipeline.start(dropoff_id)
    async with sessions() as session:
        admin = await session.scalar(select(UserOrm.id).where(UserOrm.role == "admin").limit(1))
    assert admin is not None
    await server.review_dropoff_use_case().execute(
        dropoff_id=dropoff_id, reviewer_id=admin, decision="approve", note="Checked by hand"
    )
    await server.shutdown()  # The agent never heard about the decision.

    server = _server()
    assert isinstance(server.pipeline, DropoffAgentExecutor)
    await server.pipeline.sweep()
    assert await _status(server, dropoff_id) is DropoffStatus.PAID
    async with server.uow_factory() as uow:
        assert dropoff_id not in await uow.dropoffs.list_unfinished(limit=1000)
    await server.shutdown()


async def test_detections_and_analysis_are_stored(sessions: Sessions, seed: SeedPlan) -> None:
    server = _server()
    assert isinstance(server.pipeline, DropoffAgentExecutor)
    nodes = server.pipeline._nodes
    brand_id = seed.brands[0]["id"]
    nodes._detector = FakeDetector(MAT_ITEMS)
    nodes._brand_recognizer = FakeBrandRecognizer([brand(brand_id)] * 10 + [brand(None)] * 5)
    nodes._scale_reader = FakeScaleReader("2.000")

    dropoff_id = await _upload(server, sessions)
    await server.pipeline.start(dropoff_id)

    assert await _status(server, dropoff_id) is DropoffStatus.PAID
    async with sessions() as session:
        stored = await session.execute(
            select(DetectionOrm.brand_source, func.count())
            .join(DropoffImageOrm, DropoffImageOrm.id == DetectionOrm.image_id)
            .where(DropoffImageOrm.dropoff_id == dropoff_id)
            .group_by(DetectionOrm.brand_source)
        )
        assert {source: count for source, count in stored} == {"classifier": 10, "unknown": 5}
        row = await session.get(DropoffOrm, dropoff_id)
        assert row is not None and row.expected_kg is not None
        assert row.scale_kg == row.typed_kg
        assert row.model_versions == {
            "detector": "fake-detector-1",
            "brand": "fake-brand-1",
            "scale": "fake-scale-1",
        }
        first = await session.scalar(
            select(AgentStepOrm.summary)
            .join(AgentRunOrm, AgentRunOrm.id == AgentStepOrm.run_id)
            .where(AgentRunOrm.entity_id == dropoff_id, AgentStepOrm.node == "quality_gate")
        )
        assert first is not None and first["sharpness"] > 60
    await server.shutdown()


async def test_run_lock_lets_only_one_in() -> None:
    engine = create_engine(TEST_DB_URL)
    lock, other_process, dropoff_id = PostgresRunLock(engine), PostgresRunLock(engine), uuid4()
    async with lock.hold(dropoff_id, wait_s=0) as mine:
        assert mine
        async with other_process.hold(dropoff_id, wait_s=0) as theirs:
            assert not theirs
        async with other_process.hold(uuid4(), wait_s=0) as unrelated:
            assert unrelated
    async with other_process.hold(dropoff_id, wait_s=0) as theirs:
        assert theirs
    await engine.dispose()


async def test_weight_table_uses_the_seeded_products(sessions: Sessions, seed: SeedPlan) -> None:
    table = await SqlWeightTableSource(sessions).load()
    async with sessions() as session:
        sku = (await session.execute(select(SkuOrm).limit(1))).scalar_one()
    item = table.item(DetectorClass(sku.detector_class), sku.brand_id)
    assert (item.sku_id, item.unit_weight_g) == (sku.id, sku.unit_weight_g)


async def test_brand_names_come_from_the_database_and_the_lexicon(
    sessions: Sessions, seed: SeedPlan
) -> None:
    brand = next(brand for brand in seed.brands if brand["key"] == "radhuni")
    lexicon = {"radhuni": ["Radhuni Masala"], "not-in-the-database": ["Somebody Else"]}
    known = await SqlBrandNames(sessions, lexicon).load()
    words = {spelling.words for spelling in known if spelling.brand_id == brand["id"]}
    assert {("radhuni",), ("radhuni", "masala"), ("রাঁধুনী",)} <= words
    assert ("somebody", "else") not in {spelling.words for spelling in known}
    # "Lux" is too short to prove a brand.
    assert ("lux",) not in {spelling.words for spelling in known}
