"""Unit tests for SqlAlchemyUnitOfWork Protocol conformance and deterministic seed plan."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.uow import UnitOfWork
from phero.infrastructure.db.seed import build_seed_plan
from phero.infrastructure.db.uow import SqlAlchemyUnitOfWork


def test_sqlalchemy_uow_conforms_to_protocol_and_guards_unentered_access() -> None:
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker()
    uow: UnitOfWork = SqlAlchemyUnitOfWork(factory)

    with pytest.raises(RuntimeError, match="async with"):
        _ = uow.dropoffs
    with pytest.raises(RuntimeError, match="async with"):
        _ = uow.ledger
    with pytest.raises(RuntimeError, match="async with"):
        _ = uow.outbox


def test_seed_plan_matches_buildplan_counts_and_uses_decimal() -> None:
    plan_a = build_seed_plan(historical_dropoffs=50)
    plan_b = build_seed_plan(historical_dropoffs=50)

    assert len(plan_a.companies) == 1
    assert plan_a.companies[0]["kind"] == "pro"
    assert len(plan_a.shops) == 10
    assert {s["thana"] for s in plan_a.shops} == {"Mirpur", "Uttara"}
    assert len(plan_a.collectors) == 50
    assert len(plan_a.destinations) == 3
    assert len(plan_a.vehicles) == 1
    assert plan_a.vehicles[0]["capacity_kg"] == Decimal("300.000")
    assert {o["category"] for o in plan_a.obligations} == {
        "rigid",
        "flexible",
        "eps",
        "single_use",
        "other",
    }
    assert len(plan_a.dropoffs) == 50
    assert len(plan_a.dropoff_shares) == 50
    assert all(d["seed"] is True for d in plan_a.dropoffs)
    assert all(isinstance(d["typed_kg"], Decimal) for d in plan_a.dropoffs)
    assert all(isinstance(d["payout_bdt"], Decimal) for d in plan_a.dropoffs)

    # Deterministic IDs guarantee idempotent re-seeding.
    assert [s["id"] for s in plan_a.shops] == [s["id"] for s in plan_b.shops]
    assert [d["id"] for d in plan_a.dropoffs] == [d["id"] for d in plan_b.dropoffs]
