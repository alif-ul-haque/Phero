"""In-memory AuthRepository and PasswordHasher fakes for unit and API tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from uuid import UUID

from phero.application.ports.auth import OtpChallengeRecord, PasswordHasher, UserRecord
from phero.domain.errors import ConflictError
from phero.domain.values import Phone, UserRole

DEMO_SHOP_ID = UUID("00000000-0000-4000-8000-000000000014")
DEMO_OTHER_SHOP_ID = UUID("00000000-0000-4000-8000-000000000015")
DEMO_COMPANY_A_ID = UUID("00000000-0000-4000-8000-000000000101")
DEMO_COMPANY_B_ID = UUID("00000000-0000-4000-8000-000000000102")
DEMO_SHOP_USER_ID = UUID("00000000-0000-4000-8000-000000000001")
DEMO_BRAND_A_USER_ID = UUID("00000000-0000-4000-8000-000000000002")
DEMO_BRAND_B_USER_ID = UUID("00000000-0000-4000-8000-000000000003")
DEMO_ADMIN_USER_ID = UUID("00000000-0000-4000-8000-000000000004")


class FakePasswordHasher:
    """Fast deterministic password hasher for tests that do not benchmark Argon2."""

    def hash(self, plain: str) -> str:
        return f"fake-hash:{plain}"

    def verify(self, plain: str, hashed: str) -> bool:
        return hashed == f"fake-hash:{plain}"


class FakeAuthRepository:
    """In-memory AuthRepository supporting users, shop ownership, and OTP challenges."""

    def __init__(self) -> None:
        self._users: dict[UUID, UserRecord] = {}
        self._owner_to_shop: dict[UUID, UUID] = {}
        self._challenges: list[OtpChallengeRecord] = []

    def add_user(self, user: UserRecord, *, shop_id: UUID | None = None) -> None:
        self._users[user.id] = user
        if shop_id is not None:
            self._owner_to_shop[user.id] = shop_id

    @classmethod
    def with_demo_users(
        cls,
        *,
        hasher: PasswordHasher | None = None,
    ) -> FakeAuthRepository:
        """Create a repository seeded with shopkeeper, Brand A, Brand B, and Admin."""
        pw_hasher: PasswordHasher = hasher or FakePasswordHasher()
        repo = cls()
        repo.add_user(
            UserRecord(
                id=DEMO_SHOP_USER_ID,
                role=UserRole.SHOPKEEPER,
                display_name="Md. Jamal Uddin",
                phone="+8801711000014",
                email=None,
                password_hash=None,
                company_id=None,
            ),
            shop_id=DEMO_SHOP_ID,
        )
        repo.add_user(
            UserRecord(
                id=DEMO_BRAND_A_USER_ID,
                role=UserRole.BRAND,
                display_name="Nusrat Jahan",
                phone=None,
                email="brand@shonali.example",
                password_hash=pw_hasher.hash("shonali2026"),
                company_id=DEMO_COMPANY_A_ID,
            )
        )
        repo.add_user(
            UserRecord(
                id=DEMO_BRAND_B_USER_ID,
                role=UserRole.BRAND,
                display_name="Other Brand User",
                phone=None,
                email="brand@other.example",
                password_hash=pw_hasher.hash("other2026"),
                company_id=DEMO_COMPANY_B_ID,
            )
        )
        repo.add_user(
            UserRecord(
                id=DEMO_ADMIN_USER_ID,
                role=UserRole.ADMIN,
                display_name="Phero operations",
                phone=None,
                email="admin@phero.example",
                password_hash=pw_hasher.hash("phero-admin"),
                company_id=None,
            )
        )
        return repo

    async def get_user_by_id(self, user_id: UUID) -> UserRecord | None:
        return self._users.get(user_id)

    async def get_user_by_phone(self, phone: Phone) -> UserRecord | None:
        for user in self._users.values():
            if user.phone is not None and Phone(user.phone) == phone:
                return user
        return None

    async def get_user_by_email(self, email: str) -> UserRecord | None:
        target = email.strip().lower()
        for user in self._users.values():
            if user.email is not None and user.email.lower() == target:
                return user
        return None

    async def create_user(self, user: UserRecord) -> UserRecord:
        if user.email is not None and await self.get_user_by_email(user.email) is not None:
            raise ConflictError("Email already registered.", code="EMAIL_EXISTS")
        if user.phone is not None and await self.get_user_by_phone(Phone(user.phone)) is not None:
            raise ConflictError("Phone already registered.", code="PHONE_EXISTS")
        self._users[user.id] = user
        return user

    async def get_shop_id_for_owner(self, user_id: UUID) -> UUID | None:
        return self._owner_to_shop.get(user_id)

    async def create_otp_challenge(self, challenge: OtpChallengeRecord) -> OtpChallengeRecord:
        self._challenges.append(challenge)
        return challenge

    async def get_latest_otp_challenge(self, phone: Phone) -> OtpChallengeRecord | None:
        matching = [c for c in self._challenges if Phone(c.phone) == phone]
        if not matching:
            return None
        return max(matching, key=lambda c: c.created_at)

    async def increment_otp_attempts(self, challenge_id: UUID) -> int:
        for idx, challenge in enumerate(self._challenges):
            if challenge.id == challenge_id:
                updated = replace(challenge, attempts=challenge.attempts + 1)
                self._challenges[idx] = updated
                return updated.attempts
        return 0

    async def mark_otp_consumed(self, challenge_id: UUID, consumed_at: datetime) -> None:
        for idx, challenge in enumerate(self._challenges):
            if challenge.id == challenge_id:
                self._challenges[idx] = replace(challenge, consumed_at=consumed_at)
                return
