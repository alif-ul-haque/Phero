"""SQLAlchemy 2.0 implementation of LogisticsQueryRepository (BE-15, FR-PICK-01)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import Date, cast, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.logistics import (
    DestinationRecord,
    PickupRouteRecord,
    PickupStopRecord,
    ShopDailyHistoryRow,
    VehicleRecord,
)
from phero.application.ports.network import ShopRecord
from phero.domain.errors import NotFoundError
from phero.domain.values import (
    DestinationKind,
    DropoffStatus,
    EprCategory,
    Kg,
    PackType,
    ShopStatus,
    Taka,
)
from phero.infrastructure.db.orm import (
    DestinationOrm,
    DropoffOrm,
    PickupOrm,
    PickupRouteOrm,
    ShopOrm,
    VehicleOrm,
)

_KG_QUANT = Decimal("0.001")
_VERIFIED_STATUSES = (DropoffStatus.APPROVED.value, DropoffStatus.PAID.value)


def _to_kg(value: object) -> Decimal:
    raw = value if isinstance(value, Decimal) else Decimal(str(value))
    return raw.quantize(_KG_QUANT, rounding=ROUND_HALF_UP)


def _to_shop_record(row: ShopOrm) -> ShopRecord:
    return ShopRecord(
        id=row.id,
        code=row.code,
        owner_user_id=row.owner_user_id,
        name=row.name,
        owner_name=row.owner_name,
        phone=row.phone,
        thana=row.thana,
        address=row.address,
        lat=float(row.lat),
        lng=float(row.lng),
        status=ShopStatus(row.status),
        bin_capacity_kg=Kg(row.bin_capacity_kg),
        bin_current_kg=Kg(row.bin_current_kg),
        commission_bdt_per_kg=Taka(row.commission_bdt_per_kg),
        applied_at=row.applied_at,
        approved_at=row.approved_at,
        approved_by=row.approved_by,
    )


class SqlAlchemyLogisticsQueryRepository:
    """Read-only PostgreSQL queries for approved partner shop bin fill and daily kg series."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def list_approved_shops_daily_history(
        self,
        *,
        since_utc: datetime,
    ) -> list[ShopDailyHistoryRow]:
        ts_expr = func.coalesce(DropoffOrm.decided_at, DropoffOrm.received_at)
        day_expr = cast(func.timezone("Asia/Dhaka", ts_expr), Date)
        async with self._session_factory() as session:
            shops_stmt = (
                select(ShopOrm)
                .where(ShopOrm.status == ShopStatus.APPROVED.value)
                .order_by(ShopOrm.code.asc())
            )
            shop_rows = (await session.execute(shops_stmt)).scalars().all()
            if not shop_rows:
                return []

            shop_ids = [s.id for s in shop_rows]
            daily_stmt = (
                select(
                    DropoffOrm.shop_id,
                    day_expr,
                    func.coalesce(func.sum(DropoffOrm.typed_kg), Decimal("0.000")),
                )
                .where(
                    DropoffOrm.shop_id.in_(shop_ids),
                    DropoffOrm.status.in_(_VERIFIED_STATUSES),
                    ts_expr >= since_utc,
                )
                .group_by(DropoffOrm.shop_id, day_expr)
            )
            daily_rows = (await session.execute(daily_stmt)).all()

            by_shop: dict[UUID, dict[date, Decimal]] = {sid: {} for sid in shop_ids}
            for shop_id, day_val, total_kg in daily_rows:
                day_obj = day_val if isinstance(day_val, date) else date.fromisoformat(str(day_val))
                by_shop[shop_id][day_obj] = _to_kg(total_kg)

            return [
                ShopDailyHistoryRow(
                    shop=_to_shop_record(shop),
                    daily_kg_by_day=by_shop[shop.id],
                )
                for shop in shop_rows
            ]


class SqlAlchemyPickupRepository:
    """PostgreSQL repository for vehicles, destinations, pickup routes, and custody updates."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def list_vehicles(self) -> list[VehicleRecord]:
        async with self._session_factory() as session:
            rows = (
                (await session.execute(select(VehicleOrm).order_by(VehicleOrm.name.asc())))
                .scalars()
                .all()
            )
            return [
                VehicleRecord(
                    id=row.id,
                    name=row.name,
                    capacity_kg=Kg(row.capacity_kg),
                    depot_lat=float(row.depot_lat),
                    depot_lng=float(row.depot_lng),
                )
                for row in rows
            ]

    async def list_destinations(self) -> list[DestinationRecord]:
        async with self._session_factory() as session:
            rows = (
                (await session.execute(select(DestinationOrm).order_by(DestinationOrm.name.asc())))
                .scalars()
                .all()
            )
            return [
                DestinationRecord(
                    id=row.id,
                    name=row.name,
                    kind=DestinationKind(row.kind),
                    lat=float(row.lat),
                    lng=float(row.lng),
                    accepts=tuple(PackType(p) for p in row.accepts),
                    price_bdt_per_kg=Taka(row.price_bdt_per_kg),
                )
                for row in rows
            ]

    async def save_route(self, route: PickupRouteRecord) -> PickupRouteRecord:
        async with self._session_factory() as session:
            session.add(
                PickupRouteOrm(
                    id=route.id,
                    vehicle_id=route.vehicle_id,
                    status=route.status,
                    planned_at=route.planned_at,
                    solver=route.solver,
                    solve_ms=route.solve_ms,
                    distance_km=route.distance_km,
                    stops=list(route.stops_metadata),
                )
            )
            await session.flush()  # The stops point to the route, so it has to exist first.
            for stop in route.pickups:
                session.add(
                    PickupOrm(
                        id=stop.id,
                        route_id=route.id,
                        shop_id=stop.shop_id,
                        stop_order=stop.stop_order,
                        planned_kg=stop.planned_kg.value,
                        collected_kg=(
                            stop.collected_kg.value if stop.collected_kg is not None else None
                        ),
                        destination_id=stop.destination_id,
                        epr_category=(
                            stop.epr_category.value if stop.epr_category is not None else None
                        ),
                        picked_at=stop.picked_at,
                        delivered_at=stop.delivered_at,
                    )
                )
            await session.commit()
            return route

    async def list_routes(self, *, limit: int = 20) -> list[PickupRouteRecord]:
        async with self._session_factory() as session:
            routes_stmt = (
                select(PickupRouteOrm, VehicleOrm.name)
                .join(VehicleOrm, VehicleOrm.id == PickupRouteOrm.vehicle_id)
                .order_by(PickupRouteOrm.planned_at.desc())
                .limit(limit)
            )
            route_rows = (await session.execute(routes_stmt)).all()
            if not route_rows:
                return []

            route_ids = [r.id for r, _ in route_rows]
            pickups_stmt = (
                select(PickupOrm, ShopOrm)
                .join(ShopOrm, ShopOrm.id == PickupOrm.shop_id)
                .where(PickupOrm.route_id.in_(route_ids))
                .order_by(PickupOrm.stop_order.asc())
            )
            pickup_rows = (await session.execute(pickups_stmt)).all()
            by_route: dict[UUID, list[PickupStopRecord]] = {rid: [] for rid in route_ids}
            for p_row, s_row in pickup_rows:
                by_route[p_row.route_id].append(_to_pickup_stop(p_row, s_row))

            return [
                PickupRouteRecord(
                    id=r_row.id,
                    vehicle_id=r_row.vehicle_id,
                    vehicle_name=str(v_name),
                    status=r_row.status,
                    planned_at=r_row.planned_at,
                    solver=r_row.solver,
                    solve_ms=r_row.solve_ms,
                    distance_km=r_row.distance_km,
                    stops_metadata=list(r_row.stops),
                    pickups=by_route[r_row.id],
                )
                for r_row, v_name in route_rows
            ]

    async def get_pickup(self, pickup_id: UUID) -> PickupStopRecord | None:
        async with self._session_factory() as session:
            stmt = (
                select(PickupOrm, ShopOrm)
                .join(ShopOrm, ShopOrm.id == PickupOrm.shop_id)
                .where(PickupOrm.id == pickup_id)
            )
            row = (await session.execute(stmt)).first()
            if row is None:
                return None
            return _to_pickup_stop(row[0], row[1])

    async def mark_collected(
        self,
        pickup_id: UUID,
        *,
        collected_kg: Kg,
        picked_at: datetime,
    ) -> PickupStopRecord:
        async with self._session_factory() as session:
            pickup = await session.get(PickupOrm, pickup_id)
            if pickup is None:
                raise NotFoundError("Pickup stop not found.")
            pickup.collected_kg = collected_kg.value
            pickup.picked_at = picked_at
            await session.execute(
                update(ShopOrm)
                .where(ShopOrm.id == pickup.shop_id)
                .values(bin_current_kg=Decimal("0.000"))
            )
            await session.execute(
                update(PickupRouteOrm)
                .where(PickupRouteOrm.id == pickup.route_id, PickupRouteOrm.status == "planned")
                .values(status="in_progress")
            )
            shop = await session.get(ShopOrm, pickup.shop_id)
            assert shop is not None
            await session.commit()
            return _to_pickup_stop(pickup, shop)

    async def mark_delivered(
        self,
        pickup_id: UUID,
        *,
        destination_id: UUID,
        epr_category: EprCategory,
        delivered_at: datetime,
    ) -> tuple[PickupStopRecord, bool]:
        async with self._session_factory() as session:
            pickup = await session.get(PickupOrm, pickup_id)
            if pickup is None:
                raise NotFoundError("Pickup stop not found.")
            pickup.destination_id = destination_id
            pickup.epr_category = epr_category.value
            pickup.delivered_at = delivered_at
            await session.flush()

            undelivered_stmt = select(func.count(PickupOrm.id)).where(
                PickupOrm.route_id == pickup.route_id,
                PickupOrm.delivered_at.is_(None),
            )
            remaining = int((await session.execute(undelivered_stmt)).scalar_one())
            route_completed = remaining == 0
            if route_completed:
                await session.execute(
                    update(PickupRouteOrm)
                    .where(PickupRouteOrm.id == pickup.route_id)
                    .values(status="completed")
                )
            shop = await session.get(ShopOrm, pickup.shop_id)
            assert shop is not None
            await session.commit()
            return _to_pickup_stop(pickup, shop), route_completed


def _to_pickup_stop(p_row: PickupOrm, s_row: ShopOrm) -> PickupStopRecord:
    return PickupStopRecord(
        id=p_row.id,
        route_id=p_row.route_id,
        shop_id=p_row.shop_id,
        shop_code=s_row.code,
        shop_name=s_row.name,
        thana=s_row.thana,
        lat=float(s_row.lat),
        lng=float(s_row.lng),
        stop_order=p_row.stop_order,
        planned_kg=Kg(p_row.planned_kg),
        collected_kg=Kg(p_row.collected_kg) if p_row.collected_kg is not None else None,
        destination_id=p_row.destination_id,
        epr_category=EprCategory(p_row.epr_category) if p_row.epr_category is not None else None,
        picked_at=p_row.picked_at,
        delivered_at=p_row.delivered_at,
    )
