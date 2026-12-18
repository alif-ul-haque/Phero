"""API & solver tests for BE-16: pickup route optimizer & custody (FR-PICK-02..04, AT-14)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from phero.application.ports.logistics import PickupRepository, RouteSolver
from phero.application.ports.network import ShopRecord
from phero.config import Settings
from phero.container import Container
from phero.domain.services.pickup_routing import RouteStopDemand
from phero.domain.values import Kg, LedgerEventType, ShopStatus, Taka
from phero.infrastructure.auth import PyJwtTokenService
from phero.infrastructure.db.repositories.logistics import SqlAlchemyPickupRepository
from phero.infrastructure.logistics import CapacitatedRouteSolver
from phero.presentation.main import create_app
from tests.fakes.auth import DEMO_ADMIN_USER_ID, FakeAuthRepository, FakePasswordHasher
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.logistics import (
    DEMO_ENERGY_DEST_ID,
    DEMO_RECYCLER_ID,
    FakeLogisticsQueryRepository,
    FakePickupRepository,
)
from tests.fakes.network import FakeCollectorRepository, FakeCompanyRepository, FakeShopRepository
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork

_NOW = datetime(2026, 12, 18, 12, 0, 0, tzinfo=UTC)


async def _build_routing_app() -> tuple[FastAPI, FakeShopRepository, FakeLedgerRepository]:
    settings = Settings(app_env="test", sms_provider="console")
    shops = FakeShopRepository()

    # AT-14: 10 approved shops, of which 2 are due (>= 80% of 50 kg capacity).
    for idx in range(1, 11):
        bin_kg = Decimal("44.000") if idx <= 2 else Decimal("12.000")
        await shops.add(
            ShopRecord(
                id=uuid4(),
                code=f"S-{idx:03d}",
                owner_user_id=None,
                name=f"Partner Shop {idx}",
                owner_name=f"Owner {idx}",
                phone=f"+8801711000{idx:03d}",
                thana="Mirpur" if idx <= 5 else "Uttara",
                address=f"Road {idx}, Dhaka",
                lat=23.80 + idx * 0.005,
                lng=90.36 + idx * 0.004,
                status=ShopStatus.APPROVED,
                bin_capacity_kg=Kg(Decimal("50.000")),
                bin_current_kg=Kg(bin_kg),
                commission_bdt_per_kg=Taka(Decimal("3.00")),
                applied_at=_NOW - timedelta(days=30),
                approved_at=_NOW - timedelta(days=30),
                approved_by=DEMO_ADMIN_USER_ID,
            )
        )

    dropoffs = FakeDropoffRepository(shops=shops)
    ledger = FakeLedgerRepository()
    outbox = FakeOutboxRepository()
    logistics_repo = FakeLogisticsQueryRepository(shops=shops, dropoffs=dropoffs)
    pickup_repo = FakePickupRepository.with_demo_fleet(shops=shops)

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs, ledger=ledger, outbox=outbox)

    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=shops,
        collector_repo=FakeCollectorRepository.with_demo_collector(),
        company_repo=FakeCompanyRepository.with_demo_company(),
        logistics_query_repo=logistics_repo,
        pickup_repo=pickup_repo,
        route_solver=CapacitatedRouteSolver(),
        uow_factory=_uow_factory,
        storage=FakeObjectStorage(),
        password_hasher=FakePasswordHasher(),
        token_service=PyJwtTokenService(secret=settings.jwt_secret),
        sms_sender=FakeSmsSender(),
        clock=lambda: _NOW,
    )
    return create_app(settings=settings, container=container), shops, ledger


async def _admin_headers(client: AsyncClient) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@phero.example", "password": "phero-admin"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_pickup_routing_full_at14_flow_and_ledger_custody() -> None:
    app, shops, ledger = await _build_routing_app()

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _admin_headers(client)

            # 1. Plan route for due shops (2 of 10 due) in <= 2 s.
            plan_resp = await client.post("/api/v1/admin/routes/plan", headers=headers, json={})
            assert plan_resp.status_code == 201
            route = plan_resp.json()
            assert route["status"] == "planned"
            assert route["solve_ms"] <= 2000
            assert len(route["pickups"]) == 2
            assert {p["shop_code"] for p in route["pickups"]} == {"S-001", "S-002"}

            # FR-PICK-03: PET & mono_film go to recycler; multilayer goes to energy_recovery.
            dest_by_stream = {d["pack_type"]: d for d in route["stream_destinations"]}
            assert dest_by_stream["pet"]["destination_kind"] == "recycler"
            assert dest_by_stream["mono_film"]["destination_kind"] == "recycler"
            assert dest_by_stream["multilayer"]["destination_kind"] == "energy_recovery"

            # 2. List routes returns the planned route.
            list_resp = await client.get("/api/v1/admin/routes", headers=headers)
            assert list_resp.status_code == 200
            assert len(list_resp.json()["items"]) == 1

            # 3. Collect both stops -> resets bins to 0.000 kg and appends PICKUP_COLLECTED.
            stop_1, stop_2 = route["pickups"]
            c1 = await client.post(
                f"/api/v1/admin/pickups/{stop_1['id']}/collect",
                headers=headers,
                json={"collected_kg": "43.500"},
            )
            assert c1.status_code == 200
            assert c1.json()["pickup"]["collected_kg"] == "43.500"
            assert c1.json()["route_completed"] is False

            c2 = await client.post(
                f"/api/v1/admin/pickups/{stop_2['id']}/collect",
                headers=headers,
                json={"collected_kg": "44.000"},
            )
            assert c2.status_code == 200

            # Verify shop bins were reset to 0.000 kg (FR-SHOP-05, AT-14).
            for stop in (stop_1, stop_2):
                shop = await shops.get(UUID(stop["shop_id"]))
                assert shop is not None and shop.bin_current_kg == Kg(Decimal("0.000"))
            bins_after = await client.get("/api/v1/admin/bins?due_only=true", headers=headers)
            assert bins_after.status_code == 200
            assert bins_after.json()["due_count"] == 0

            # 4. Deliver both stops -> appends BATCH_DELIVERED and marks route completed.
            d1 = await client.post(
                f"/api/v1/admin/pickups/{stop_1['id']}/deliver",
                headers=headers,
                json={"destination_id": str(DEMO_RECYCLER_ID), "epr_category": "rigid"},
            )
            assert d1.status_code == 200
            assert d1.json()["route_completed"] is False

            d2 = await client.post(
                f"/api/v1/admin/pickups/{stop_2['id']}/deliver",
                headers=headers,
                json={"destination_id": str(DEMO_ENERGY_DEST_ID), "epr_category": "flexible"},
            )
            assert d2.status_code == 200
            assert d2.json()["route_completed"] is True

            # Route status is now 'completed' and ledger chain verifies cleanly.
            routes_after = await client.get("/api/v1/admin/routes", headers=headers)
            assert routes_after.json()["items"][0]["status"] == "completed"

            entries = await ledger.list_entries(from_seq=1, limit=20)
            assert [e.event_type for e in entries] == [
                LedgerEventType.PICKUP_COLLECTED,
                LedgerEventType.PICKUP_COLLECTED,
                LedgerEventType.BATCH_DELIVERED,
                LedgerEventType.BATCH_DELIVERED,
            ]
            verify_resp = await client.get("/api/v1/ledger/verify")
            assert verify_resp.status_code == 200
            assert verify_resp.json()["ok"] is True


def test_route_solver_handles_50_shops_under_2s_and_respects_capacity_fr_pick_02() -> None:
    solver = CapacitatedRouteSolver(force_fallback=True)
    stops = [
        RouteStopDemand(
            shop_id=uuid4(),
            shop_code=f"S-{i:03d}",
            shop_name=f"Shop {i}",
            thana="Mirpur",
            lat=23.75 + (i % 10) * 0.01,
            lng=90.34 + (i // 10) * 0.01,
            demand_kg=Decimal("20.000"),
        )
        for i in range(50)
    ]
    solution = solver.solve(
        depot_lat=23.80,
        depot_lng=90.36,
        capacity_kg=Decimal("250.000"),
        stops=stops,
    )
    assert solution.solve_ms <= 2000
    assert solution.distance_km > Decimal("0.00")
    total_load = sum((s.demand_kg for s in solution.ordered_stops), Decimal("0.000"))
    assert total_load <= Decimal("250.000")
    assert len(solution.ordered_stops) == 12


async def test_pickup_custody_conflicts_and_rbac() -> None:
    app, _shops, _ledger = await _build_routing_app()

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Unauthenticated -> 401; Brand -> 403.
            assert (await client.post("/api/v1/admin/routes/plan")).status_code == 401
            brand_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "brand@shonali.example", "password": "shonali2026"},
            )
            brand_headers = {"Authorization": f"Bearer {brand_login.json()['access_token']}"}
            brand_resp = await client.post("/api/v1/admin/routes/plan", headers=brand_headers)
            assert brand_resp.status_code == 403

            headers = await _admin_headers(client)
            plan = await client.post("/api/v1/admin/routes/plan", headers=headers, json={})
            pickup_id = plan.json()["pickups"][0]["id"]

            # Deliver before collect -> 409 PICKUP_NOT_COLLECTED.
            early_deliver = await client.post(
                f"/api/v1/admin/pickups/{pickup_id}/deliver",
                headers=headers,
                json={"destination_id": str(DEMO_RECYCLER_ID), "epr_category": "rigid"},
            )
            assert early_deliver.status_code == 409
            assert early_deliver.json()["code"] == "PICKUP_NOT_COLLECTED"

            # Double collect -> 409 PICKUP_ALREADY_COLLECTED.
            first_collect = await client.post(
                f"/api/v1/admin/pickups/{pickup_id}/collect",
                headers=headers,
                json={"collected_kg": "40.000"},
            )
            assert first_collect.status_code == 200
            second_collect = await client.post(
                f"/api/v1/admin/pickups/{pickup_id}/collect",
                headers=headers,
                json={"collected_kg": "40.000"},
            )
            assert second_collect.status_code == 409
            assert second_collect.json()["code"] == "PICKUP_ALREADY_COLLECTED"


def test_sqlalchemy_pickup_repo_and_solver_conform_to_protocols() -> None:
    def _check(
        repo: SqlAlchemyPickupRepository,
        solver: CapacitatedRouteSolver,
    ) -> tuple[PickupRepository, RouteSolver]:
        return repo, solver

    assert callable(_check)
