"""Starting, resuming and recovering the agent the way the API does (AG-03, NFR-REL-01/02)."""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

import pytest

from phero.application.ports.dropoffs import DropoffImageRecord
from phero.application.ports.ml import DetectionResult, ImageRef
from phero.domain.values import DropoffStatus
from phero.infrastructure.ai.agent.memory import in_memory_checkpointer
from tests.agents.world import BLURRED, GOOD, MAT_ITEMS, World, over_cap
from tests.fakes.ml import FakeDetector, FakeIntegrityChecker, FakeQualityGate


def _run_statuses(world: World) -> list[tuple[str, str | None]]:
    return [(run.status, run.outcome) for run in world.telemetry.runs.values()]


async def _nodes(world: World) -> list[str]:
    steps = await world.telemetry.list_steps_for_dropoff(world.dropoff_id)
    return [step.node for step in steps]


async def test_start_pays_and_saves_steps_and_evidence() -> None:
    world = World()
    await world.receive()
    await world.executor().start(world.dropoff_id)

    assert await world.status() is DropoffStatus.PAID
    assert (await _nodes(world))[:2] == ["quality_gate", "detect"]
    assert (await _nodes(world))[-1] == "notify"
    assert _run_statuses(world) == [("finished", "paid")]

    detections = world.dropoffs.get_detections(world.dropoff_id)
    assert len(detections) == 15
    assert {d.model_version for d in detections} == {"fake-detector-1"}
    assert (await world.record()).model_versions == {
        "detector": "fake-detector-1",
        "brand": "fake-brand-1",
        "scale": "fake-scale-1",
    }
    assert str(world.dropoffs.get_analysis(world.dropoff_id)["expected_kg"]) == "0.0725"
    assert str(world.dropoffs.get_analysis(world.dropoff_id)["scale_kg"]) == "2.00"


async def test_held_dropoff_survives_a_restart_and_is_paid_once() -> None:
    world = World(integrity=over_cap())
    await world.receive()
    await world.executor().start(world.dropoff_id)
    assert await world.status() is DropoffStatus.HELD
    assert world.provider.calls == []

    after_restart = world.executor()
    await after_restart.start(world.dropoff_id)  # Nothing to do: it waits for the admin.
    assert await world.status() is DropoffStatus.HELD
    await after_restart.resume(world.dropoff_id, await world.decide("approve"))

    assert await world.status() is DropoffStatus.PAID
    assert world.provider.paid_count == 1
    assert (await _nodes(world)).count("detect") == 1
    assert _run_statuses(world) == [("paused", "held"), ("finished", "paid")]


async def test_starting_twice_at_the_same_time_pays_once() -> None:
    world = World()
    await world.receive()
    first, second = world.executor(), world.executor()
    await asyncio.gather(first.start(world.dropoff_id), second.start(world.dropoff_id))

    assert world.detector.calls == 1
    assert len(world.provider.calls) == 1
    assert await world.events() == ["DROPOFF_ACCEPTED", "PAYOUT_SENT"]


async def test_approval_waits_until_the_first_run_has_let_go() -> None:
    world = World(integrity=over_cap())
    await world.receive()
    executor = world.executor()
    await executor.start(world.dropoff_id)
    payload = await world.decide("approve")

    async with world.lock.hold(world.dropoff_id, wait_s=0):
        resume = asyncio.create_task(executor.resume(world.dropoff_id, payload))
        await asyncio.sleep(0.05)
        assert world.provider.calls == []
    await resume
    assert await world.status() is DropoffStatus.PAID


async def test_sweeper_skips_a_dropoff_another_process_is_working_on() -> None:
    world = World()
    await world.receive()
    async with world.lock.hold(world.dropoff_id, wait_s=0):
        await world.executor().sweep()
        assert world.quality.images == []
    await world.executor().sweep()
    assert await world.status() is DropoffStatus.PAID


async def test_sweeper_continues_a_run_that_was_cut_off() -> None:
    reached = asyncio.Event()

    class StuckOnce(FakeDetector):
        async def detect(self, image: ImageRef) -> DetectionResult:
            if not reached.is_set():
                reached.set()
                await asyncio.sleep(60)
            return await super().detect(image)

    world = World(detector=StuckOnce(MAT_ITEMS))
    await world.receive()
    run = asyncio.create_task(world.executor().start(world.dropoff_id))
    await reached.wait()
    run.cancel()  # The server shuts down in the middle of `detect`.
    with pytest.raises(asyncio.CancelledError):
        await run
    assert await world.status() is DropoffStatus.PROCESSING

    await world.executor().sweep()

    assert await world.status() is DropoffStatus.PAID
    assert len(world.quality.images) == 1, "finished steps are not repeated"
    assert _run_statuses(world) == [("interrupted", None), ("finished", "paid")]


@pytest.mark.parametrize(("decision", "paid"), [("approve", 1), ("reject", 0)])
async def test_decision_stored_just_before_a_crash_still_counts(decision: str, paid: int) -> None:
    world = World(integrity=over_cap())
    await world.receive()
    await world.executor().start(world.dropoff_id)
    await world.decide(decision)  # The server stops before it can resume the agent.

    restarted = world.executor()
    await restarted.sweep()
    await restarted.sweep()
    assert world.provider.paid_count == paid


async def test_new_photo_stored_just_before_a_crash_still_counts() -> None:
    world = World(quality=FakeQualityGate(BLURRED, GOOD))
    await world.receive()
    await world.executor().start(world.dropoff_id)
    assert await world.status() is DropoffStatus.RETAKE_REQUESTED
    await world.dropoffs.record_retake(world.dropoff_id, image=world.photo("mat", 1, "c"))

    await world.executor().sweep()

    assert [i.storage_key for i in world.quality.images] == ["mat_0.jpg", "mat_1.jpg"]
    assert await world.status() is DropoffStatus.PAID


@pytest.mark.parametrize(("decision", "paid"), [("approve", 1), ("reject", 0)])
async def test_lost_memory_never_overrides_the_admin(decision: str, paid: int) -> None:
    world = World(integrity=over_cap())
    await world.receive()
    await world.executor().start(world.dropoff_id)
    payload = await world.decide(decision)

    # A second look would pay at once, so only the admin's decision can stop it.
    world.nodes._integrity_checker = FakeIntegrityChecker()
    world.memory = in_memory_checkpointer()
    await world.executor().resume(world.dropoff_id, payload)

    assert world.provider.paid_count == paid


async def test_broken_progress_log_does_not_stop_the_payment() -> None:
    world = World()

    async def broken(*_: Any, **__: Any) -> UUID:
        raise ConnectionError("log table is gone")

    world.telemetry.start_run = broken  # type: ignore[method-assign]
    await world.receive()
    await world.executor().start(world.dropoff_id)
    assert await world.status() is DropoffStatus.PAID


async def test_sweeper_stops_after_three_failures() -> None:
    world = World()
    await world.receive()
    attempts = 0

    async def no_images(dropoff_id: UUID) -> list[DropoffImageRecord]:
        nonlocal attempts
        attempts += 1
        return []

    world.dropoffs.list_images = no_images  # type: ignore[method-assign]
    executor = world.executor()
    for _ in range(5):
        await executor.sweep()
    assert attempts == 3
    assert world.provider.calls == []
