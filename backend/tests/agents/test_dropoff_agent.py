"""Every path of the drop-off agent, run end to end with fake models (AG-01, FR-DEC)."""

from __future__ import annotations

import asyncio
import logging
from decimal import Decimal
from typing import Any

import pytest

from phero.application.ports.ml import ImageRef
from phero.domain.services.sms_templates import render_held_sms, render_rejected_sms
from phero.domain.values import DropoffStatus, GeoPoint, Kg, OutboxTopic, PayoutStatus
from phero.infrastructure.ai.agent.dropoff import NodeTimeouts
from tests.agents.world import BLURRED, GOOD, PRAN, SUNSILK, WEIGHTS, World, duplicate, over_cap
from tests.fakes.ml import (
    FakeBrandRecognizer,
    FakeDetector,
    FakeIntegrityChecker,
    FakeQualityGate,
    FakeScaleReader,
    FakeWeightTableSource,
)
from tests.fakes.payout import FakePayoutProvider
from tests.fakes.uow import FakeUnitOfWork


def _nodes(state: dict[str, Any]) -> list[str]:
    return [step.node for step in state["steps"]]


async def test_pay_splits_the_weight_and_pays_once() -> None:
    world = World()
    state = await world.submit()

    assert _nodes(state) == [
        "quality_gate",
        "detect",
        "attribute_brands",
        "check_weight",
        "check_integrity",
        "decide",
        "accept",
        "payout",
        "notify",
    ]
    record = await world.record()
    assert record.status is DropoffStatus.PAID
    assert str(record.payout_bdt) == "24.00"
    assert await world.events() == ["DROPOFF_ACCEPTED", "PAYOUT_SENT"]
    assert await world.outbox_topics() == [OutboxTopic.SMS_SEND]

    # 25 g + 40 g + 7.5 g = 72.5 g on the mat, scaled up to the typed 2 kg.
    kg = {s.brand_id: s.kg.value for s in world.dropoffs.get_shares(world.dropoff_id)}
    assert kg == {SUNSILK: Decimal("0.690"), PRAN: Decimal("1.103"), None: Decimal("0.207")}
    assert state["model_versions"] == {
        "detector": "fake-detector-1",
        "brand": "fake-brand-1",
        "scale": "fake-scale-1",
    }


async def test_duplicate_photo_is_blocked_without_money_at02() -> None:
    world = World(integrity=duplicate())
    state = await world.submit()

    assert _nodes(state)[-2:] == ["close_blocked", "notify"]
    assert await world.status() is DropoffStatus.BLOCKED
    assert await world.events() == ["DROPOFF_BLOCKED"]
    assert world.dropoffs.get_shares(world.dropoff_id) == []
    assert world.provider.calls == []
    assert await world.sent_sms() == [render_rejected_sms(dropoff_code="D-1043")]


async def test_hold_pauses_then_approval_pays_without_detecting_again_at04() -> None:
    world = World(integrity=over_cap(), typed_kg="25")
    paused = await world.submit()

    assert paused["__interrupt__"][0].value["reasons"] == ("OVER_DAILY_CAP",)
    assert await world.status() is DropoffStatus.HELD
    assert await world.events() == ["DROPOFF_HELD"]
    assert world.provider.calls == []
    assert [c.code for c in world.dropoffs.get_checks(world.dropoff_id)][-1] == "OVER_DAILY_CAP"

    state = await world.review("approve")

    assert world.detector.calls == 1
    assert world.brands.calls == 1
    assert _nodes(state).count("detect") == 1
    assert await world.status() is DropoffStatus.PAID
    assert world.provider.paid_count == 1
    assert len(await world.sent_sms()) == 2  # "held", then "paid"
    assert await world.events() == [
        "DROPOFF_HELD",
        "REVIEW_DECIDED",
        "DROPOFF_ACCEPTED",
        "PAYOUT_SENT",
    ]


async def test_hold_then_rejection_pays_nothing_at05() -> None:
    world = World(integrity=over_cap())
    await world.submit()
    state = await world.review("reject")

    assert _nodes(state)[-2:] == ["close_rejected", "notify"]
    assert await world.status() is DropoffStatus.REJECTED
    assert await world.events() == ["DROPOFF_HELD", "REVIEW_DECIDED"]
    assert world.provider.calls == []
    assert await world.sent_sms() == [
        render_held_sms(dropoff_code="D-1043"),
        render_rejected_sms(dropoff_code="D-1043"),
    ]


async def test_blurred_three_times_asks_twice_then_holds_at06() -> None:
    world = World(quality=FakeQualityGate(BLURRED))

    first = await world.submit()
    assert first["__interrupt__"][0].value["kind"] == "retake"
    assert await world.status() is DropoffStatus.RETAKE_REQUESTED

    second = await world.retake(1)
    assert second["__interrupt__"][0].value["kind"] == "retake"

    third = await world.retake(2)
    assert third["__interrupt__"][0].value["kind"] == "review"
    assert await world.status() is DropoffStatus.HELD
    assert (await world.record()).reasons == ("QUALITY_BLUR", "RETAKES_EXHAUSTED")
    assert [i.storage_key for i in world.quality.images] == ["mat_0.jpg", "mat_1.jpg", "mat_2.jpg"]
    assert world.detector.calls == 0

    # If a person still approves, the weight counts for nobody instead of disappearing.
    await world.review("approve")
    assert await world.status() is DropoffStatus.PAID
    shares = world.dropoffs.get_shares(world.dropoff_id)
    assert [(s.brand_id, str(s.kg)) for s in shares] == [(None, "2.000")]


async def test_good_retake_continues_to_payment() -> None:
    world = World(quality=FakeQualityGate(BLURRED, GOOD))
    await world.submit()
    await world.retake(1)
    assert await world.status() is DropoffStatus.PAID


async def test_inflated_weight_on_a_full_mat_is_held() -> None:
    world = World(typed_kg="2.0", all_items_on_mat=True)  # 72.5 g on the mat
    await world.submit()
    assert (await world.record()).reasons == ("WEIGHT_IMPLAUSIBLE",)


@pytest.mark.parametrize(
    ("broken", "reason"),
    [
        ({"detector": FakeDetector(error=RuntimeError("boom"))}, "MODEL_ERROR"),
        ({"detector": FakeDetector([])}, "QUALITY_TOO_FEW_ITEMS"),
        ({"integrity": FakeIntegrityChecker(error=RuntimeError("boom"))}, "CHECK_ERROR"),
        ({"weights": FakeWeightTableSource(WEIGHTS, error=RuntimeError("boom"))}, "CHECK_ERROR"),
    ],
)
async def test_anything_broken_holds_and_never_pays(broken: dict[str, Any], reason: str) -> None:
    world = World(**broken)
    await world.submit()
    assert await world.status() is DropoffStatus.HELD
    assert (await world.record()).reasons == (reason,)
    assert world.provider.calls == []


async def test_slow_model_counts_as_failed() -> None:
    class StuckDetector(FakeDetector):
        async def detect(self, image: ImageRef) -> Any:
            await asyncio.sleep(5)

    world = World(detector=StuckDetector(), timeouts=NodeTimeouts(detect=0.01))
    await world.submit()
    assert (await world.record()).reasons == ("MODEL_ERROR",)


async def test_brand_model_failure_pays_the_collector_but_credits_no_brand() -> None:
    world = World(brands=FakeBrandRecognizer(error=RuntimeError("boom")))
    await world.submit()
    assert await world.status() is DropoffStatus.PAID
    assert {s.brand_id for s in world.dropoffs.get_shares(world.dropoff_id)} == {None}


async def test_another_weight_on_the_scale_is_held() -> None:
    world = World(typed_kg="2.0", scale=FakeScaleReader("1.350"))
    await world.submit()
    record = await world.record()
    assert record.status is DropoffStatus.HELD
    assert "SCALE_MISMATCH" in record.reasons
    assert world.provider.calls == []


@pytest.mark.parametrize("scale", [FakeScaleReader(), FakeScaleReader(error=RuntimeError("boom"))])
async def test_an_unreadable_scale_warns_and_never_stops_the_payment(
    scale: FakeScaleReader,
) -> None:
    world = World(scale=scale)
    state = await world.submit()
    assert (await world.record()).status is DropoffStatus.PAID
    assert "SCALE_UNREADABLE" in [c.code.value for c in state["checks"] if c.is_raised]


async def test_payout_failure_is_queued_for_retry_without_sms_at08() -> None:
    world = World(provider=FakePayoutProvider(fail_next_n=1))
    await world.submit()
    assert await world.status() is DropoffStatus.PAYOUT_FAILED
    assert await world.outbox.claim_batch() == []  # Not at once: the provider needs time.
    assert await world.outbox_topics() == [OutboxTopic.PAYOUT_RETRY]
    assert await world.events() == ["DROPOFF_ACCEPTED"]


async def test_payout_crash_is_also_queued_for_retry() -> None:
    class CrashingProvider(FakePayoutProvider):
        async def pay(self, req: Any) -> Any:
            raise ConnectionError("network down")

    world = World(provider=CrashingProvider())
    await world.submit()
    assert await world.status() is DropoffStatus.PAYOUT_FAILED
    assert await world.outbox.claim_batch() == []  # Not at once: the provider needs time.
    assert await world.outbox_topics() == [OutboxTopic.PAYOUT_RETRY]


async def test_lost_commit_reply_does_not_repeat_the_ledger_entry_or_sms() -> None:
    """The database commits but the answer is lost, so the step runs again."""
    failures = iter([True])

    def flaky(uow: FakeUnitOfWork) -> FakeUnitOfWork:
        original = uow.commit

        async def commit() -> None:
            await original()
            if next(failures, False):
                # Keep the committed data, as PostgreSQL would.
                uow._dropoffs_snap = uow._ledger_snap = uow._outbox_snap = uow._payouts_snap = None
                raise ConnectionError("reply lost")

        uow.commit = commit  # type: ignore[method-assign]
        return uow

    world = World(integrity=over_cap(), uow_wrapper=flaky)
    await world.submit()
    assert await world.events() == ["DROPOFF_HELD"]
    assert await world.outbox_topics() == [OutboxTopic.SMS_SEND]


async def test_checkpoints_hold_only_allowed_types_and_no_phone(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        world = World(integrity=over_cap(), gps=GeoPoint(lat=23.75, lng=90.39))
        await world.submit()
        await world.review("approve")
        saved = (await world.agent.aget_state(world.config)).values
    assert saved["typed_kg"] == Kg(Decimal("2"))
    assert saved["gps"] == world.gps
    assert saved["review"].decision == "approve"
    assert saved["payout_status"] is PayoutStatus.SENT
    # Saved tuples come back as lists, so compare the contents.
    assert list(saved["shares"]) == world.dropoffs.get_shares(world.dropoff_id)
    assert "deserializ" not in caplog.text.lower()
    assert "01712" not in repr(saved)
