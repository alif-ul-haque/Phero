"""SQLAlchemy 2.0 implementations of ShopRepository, CollectorRepository, and CompanyRepository."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.network import CollectorRecord, CompanyRecord, ShopRecord
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.values import CompanyKind, Kg, Phone, RewardType, ShopStatus, Taka
from phero.infrastructure.db.orm import CollectorOrm, CompanyOrm, ShopOrm


def _to_shop(row: ShopOrm) -> ShopRecord:
    return ShopRecord(
        id=row.id,
        code=row.code,
        owner_user_id=row.owner_user_id,
        name=row.name,
        owner_name=row.owner_name,
        phone=row.phone,
        thana=row.thana,
        address=row.address,
        lat=row.lat,
        lng=row.lng,
        status=ShopStatus(row.status),
        bin_capacity_kg=Kg(row.bin_capacity_kg),
        bin_current_kg=Kg(row.bin_current_kg),
        commission_bdt_per_kg=Taka(row.commission_bdt_per_kg),
        applied_at=row.applied_at,
        approved_at=row.approved_at,
        approved_by=row.approved_by,
    )


def _to_collector(row: CollectorOrm) -> CollectorRecord:
    phone_str = row.phone or "+8801700000000"
    payout_str = row.payout_msisdn or phone_str
    return CollectorRecord(
        id=row.id,
        code=row.code,
        phone=Phone(phone_str),
        name=row.name or "",
        payout_msisdn=Phone(payout_str),
        reward_pref=RewardType(row.reward_pref),
        registered_shop_id=row.registered_shop_id,
        daily_cap_kg=Kg(row.daily_cap_kg),
        consent_at=row.consent_at,
        created_at=row.created_at,
    )


def _to_company(row: CompanyOrm) -> CompanyRecord:
    return CompanyRecord(
        id=row.id,
        name=row.name,
        kind=CompanyKind(row.kind),
        created_at=row.created_at,
    )


class SqlAlchemyShopRepository:
    """PostgreSQL partner shop repository."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def add(self, shop: ShopRecord) -> ShopRecord:
        async with self._session_factory() as session:
            row = ShopOrm(
                id=shop.id,
                code=shop.code,
                owner_user_id=shop.owner_user_id,
                name=shop.name,
                owner_name=shop.owner_name,
                phone=shop.phone,
                thana=shop.thana,
                address=shop.address,
                lat=shop.lat,
                lng=shop.lng,
                status=shop.status.value,
                bin_capacity_kg=shop.bin_capacity_kg.value,
                bin_current_kg=shop.bin_current_kg.value,
                commission_bdt_per_kg=shop.commission_bdt_per_kg.value,
                applied_at=shop.applied_at,
                approved_at=shop.approved_at,
                approved_by=shop.approved_by,
            )
            session.add(row)
            await session.commit()
            return _to_shop(row)

    async def get(self, shop_id: UUID) -> ShopRecord | None:
        async with self._session_factory() as session:
            row = await session.get(ShopOrm, shop_id)
            return _to_shop(row) if row is not None else None

    async def get_by_owner(self, owner_user_id: UUID) -> ShopRecord | None:
        async with self._session_factory() as session:
            stmt = select(ShopOrm).where(ShopOrm.owner_user_id == owner_user_id).limit(1)
            row = (await session.execute(stmt)).scalar_one_or_none()
            return _to_shop(row) if row is not None else None

    async def list_by_status(
        self,
        *,
        status: ShopStatus | None = None,
        limit: int = 20,
    ) -> list[ShopRecord]:
        async with self._session_factory() as session:
            stmt = select(ShopOrm)
            if status is not None:
                stmt = stmt.where(ShopOrm.status == status.value)
            stmt = stmt.order_by(ShopOrm.applied_at.desc()).limit(limit)
            rows = (await session.execute(stmt)).scalars().all()
            return [_to_shop(row) for row in rows]

    async def update_status(
        self,
        shop_id: UUID,
        *,
        status: ShopStatus,
        approved_at: datetime | None,
        approved_by: UUID | None,
    ) -> ShopRecord:
        async with self._session_factory() as session:
            row = await session.get(ShopOrm, shop_id)
            if row is None:
                raise NotFoundError("Shop not found.")
            row.status = status.value
            row.approved_at = approved_at
            row.approved_by = approved_by
            await session.commit()
            return _to_shop(row)

    async def next_code(self) -> str:
        async with self._session_factory() as session:
            count = (await session.execute(select(func.count(ShopOrm.id)))).scalar_one()
            return f"S-{count + 101:03d}"


class SqlAlchemyCollectorRepository:
    """PostgreSQL collector repository."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def add(self, collector: CollectorRecord) -> CollectorRecord:
        async with self._session_factory() as session:
            row = CollectorOrm(
                id=collector.id,
                code=collector.code,
                phone=collector.phone.e164,
                name=collector.name,
                payout_msisdn=collector.payout_msisdn.e164,
                reward_pref=collector.reward_pref.value,
                registered_shop_id=collector.registered_shop_id,
                daily_cap_kg=collector.daily_cap_kg.value,
                consent_at=collector.consent_at,
                created_at=collector.created_at,
            )
            session.add(row)
            try:
                await session.commit()
            except IntegrityError as exc:
                await session.rollback()
                raise ConflictError(
                    "A collector with this phone number is already registered.",
                    code="COLLECTOR_EXISTS",
                ) from exc
            return _to_collector(row)

    async def get(self, collector_id: UUID) -> CollectorRecord | None:
        async with self._session_factory() as session:
            row = await session.get(CollectorOrm, collector_id)
            return _to_collector(row) if row is not None else None

    async def find_by_phone(self, phone: Phone) -> CollectorRecord | None:
        async with self._session_factory() as session:
            stmt = select(CollectorOrm).where(
                CollectorOrm.phone.in_([phone.e164, phone.local]),
                CollectorOrm.erased_at.is_(None),
            )
            row = (await session.execute(stmt)).scalar_one_or_none()
            return _to_collector(row) if row is not None else None

    async def list_recent(self, *, limit: int = 50) -> list[CollectorRecord]:
        async with self._session_factory() as session:
            stmt = (
                select(CollectorOrm)
                .where(CollectorOrm.erased_at.is_(None))
                .order_by(CollectorOrm.created_at.desc())
                .limit(limit)
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [_to_collector(row) for row in rows]

    async def next_code(self) -> str:
        async with self._session_factory() as session:
            count = (await session.execute(select(func.count(CollectorOrm.id)))).scalar_one()
            return f"P-{count + 1001:04d}"


class SqlAlchemyCompanyRepository:
    """PostgreSQL producer/brand/PRO company repository."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def add_company(self, company: CompanyRecord) -> CompanyRecord:
        async with self._session_factory() as session:
            row = CompanyOrm(
                id=company.id,
                name=company.name,
                kind=company.kind.value,
                created_at=company.created_at,
            )
            session.add(row)
            await session.commit()
            return _to_company(row)

    async def get_company(self, company_id: UUID) -> CompanyRecord | None:
        async with self._session_factory() as session:
            row = await session.get(CompanyOrm, company_id)
            return _to_company(row) if row is not None else None
