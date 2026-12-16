"""SQLAlchemy 2.0 implementation of AuthRepository."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.auth import OtpChallengeRecord, UserRecord
from phero.domain.errors import ConflictError
from phero.domain.values import Phone, UserRole
from phero.infrastructure.db.orm import OtpChallengeOrm, ShopOrm, UserOrm


def _to_user(row: UserOrm) -> UserRecord:
    return UserRecord(
        id=row.id,
        role=UserRole(row.role),
        display_name=row.display_name,
        phone=row.phone,
        email=row.email,
        password_hash=row.password_hash,
        company_id=row.company_id,
        status=row.status,
    )


def _to_challenge(row: OtpChallengeOrm) -> OtpChallengeRecord:
    return OtpChallengeRecord(
        id=row.id,
        phone=row.phone,
        code_hash=row.code_hash,
        expires_at=row.expires_at,
        attempts=row.attempts,
        consumed_at=row.consumed_at,
        created_at=row.created_at,
    )


class SqlAlchemyAuthRepository:
    """PostgreSQL AuthRepository querying users, shops, and otp_challenges."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def get_user_by_id(self, user_id: UUID) -> UserRecord | None:
        async with self._session_factory() as session:
            row = await session.get(UserOrm, user_id)
            return _to_user(row) if row is not None else None

    async def get_user_by_phone(self, phone: Phone) -> UserRecord | None:
        async with self._session_factory() as session:
            stmt = select(UserOrm).where(UserOrm.phone.in_([phone.e164, phone.local]))
            row = (await session.execute(stmt)).scalar_one_or_none()
            return _to_user(row) if row is not None else None

    async def get_user_by_email(self, email: str) -> UserRecord | None:
        async with self._session_factory() as session:
            stmt = select(UserOrm).where(func.lower(UserOrm.email) == email.strip().lower())
            row = (await session.execute(stmt)).scalar_one_or_none()
            return _to_user(row) if row is not None else None

    async def create_user(self, user: UserRecord) -> UserRecord:
        async with self._session_factory() as session:
            row = UserOrm(
                id=user.id,
                role=user.role.value,
                phone=user.phone,
                email=user.email,
                password_hash=user.password_hash,
                display_name=user.display_name,
                company_id=user.company_id,
                status=user.status,
            )
            session.add(row)
            try:
                await session.commit()
            except IntegrityError as exc:
                await session.rollback()
                raise ConflictError(
                    "An account with this email or phone already exists.",
                    code="USER_EXISTS",
                ) from exc
            return _to_user(row)

    async def get_shop_id_for_owner(self, user_id: UUID) -> UUID | None:
        async with self._session_factory() as session:
            stmt = select(ShopOrm.id).where(ShopOrm.owner_user_id == user_id).limit(1)
            return (await session.execute(stmt)).scalar_one_or_none()

    async def create_otp_challenge(self, challenge: OtpChallengeRecord) -> OtpChallengeRecord:
        async with self._session_factory() as session:
            row = OtpChallengeOrm(
                id=challenge.id,
                phone=challenge.phone,
                code_hash=challenge.code_hash,
                expires_at=challenge.expires_at,
                attempts=challenge.attempts,
                consumed_at=challenge.consumed_at,
                created_at=challenge.created_at,
            )
            session.add(row)
            await session.commit()
            return _to_challenge(row)

    async def get_latest_otp_challenge(self, phone: Phone) -> OtpChallengeRecord | None:
        async with self._session_factory() as session:
            stmt = (
                select(OtpChallengeOrm)
                .where(OtpChallengeOrm.phone.in_([phone.e164, phone.local]))
                .order_by(OtpChallengeOrm.created_at.desc())
                .limit(1)
            )
            row = (await session.execute(stmt)).scalar_one_or_none()
            return _to_challenge(row) if row is not None else None

    async def increment_otp_attempts(self, challenge_id: UUID) -> int:
        async with self._session_factory() as session:
            row = await session.get(OtpChallengeOrm, challenge_id)
            if row is None:
                return 0
            row.attempts += 1
            await session.commit()
            return row.attempts

    async def mark_otp_consumed(self, challenge_id: UUID, consumed_at: datetime) -> None:
        async with self._session_factory() as session:
            row = await session.get(OtpChallengeOrm, challenge_id)
            if row is None:
                return
            row.consumed_at = consumed_at
            await session.commit()
