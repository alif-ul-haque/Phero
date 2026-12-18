"""A van route on PostgreSQL: plan, collect, deliver, and the custody entries (AT-14)."""

from __future__ import annotations

import os
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import update

from phero.domain.values import EprCategory, LedgerEventType
from phero.infrastructure.db.orm import DestinationOrm, ShopOrm, VehicleOrm
from tests.integration.server import Sessions, new_people, start_server

TEST_DB_URL = os.environ.get("PHERO_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not TEST_DB_URL, reason="Set PHERO_TEST_DATABASE_URL")


async def test_route_is_stored_and_completed_with_custody_entries(sessions: Sessions) -> None:
    shops = [(await new_people(sessions)).shop_id for _ in range(2)]
    destination_id = uuid4()
    async with sessions() as session:
        session.add(
            VehicleOrm(
                id=uuid4(),
                name="Test van",
                capacity_kg=Decimal("5000.000"),
                depot_lat=23.81,
                depot_lng=90.41,
            )
        )
        session.add(
            DestinationOrm(
                id=destination_id,
                name="Test kiln",
                kind="energy_recovery",
                lat=23.92,
                lng=90.31,
                accepts=["multilayer"],
                price_bdt_per_kg=Decimal("14.00"),
            )
        )
        await session.execute(
            update(ShopOrm).where(ShopOrm.id.in_(shops)).values(bin_current_kg=Decimal("41.500"))
        )
        await session.commit()

    server = start_server(TEST_DB_URL)
    try:
        planned = await server.plan_pickup_route_use_case().execute(shop_ids=shops)
        assert {stop.shop_id for stop in planned.route.pickups} == set(shops)
        assert planned.route.solve_ms <= 2000

        for number, stop in enumerate(planned.route.pickups, start=1):
            collected = await server.collect_pickup_use_case().execute(
                pickup_id=stop.id, collected_kg=Decimal("41.500")
            )
            delivered = await server.deliver_pickup_use_case().execute(
                pickup_id=stop.id,
                destination_id=destination_id,
                epr_category=EprCategory.FLEXIBLE,
            )
            assert delivered.ledger_seq > collected.ledger_seq
            assert delivered.route_completed is (number == len(shops))

        listed = await server.list_pickup_routes_use_case().execute(limit=100)
        stored = next(route for route in listed if route.id == planned.route.id)
        assert stored.status == "completed"
        async with sessions() as session:
            for shop_id in shops:
                shop = await session.get(ShopOrm, shop_id)
                assert shop is not None and shop.bin_current_kg == 0
        async with server.uow_factory() as uow:
            (entry,) = await uow.ledger.list_entries(from_seq=delivered.ledger_seq, limit=1)
            assert entry.event_type == LedgerEventType.BATCH_DELIVERED
    finally:
        await server.shutdown()
