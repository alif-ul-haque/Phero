"""Authentication, password hashing, OTP hashing, and JWT token ports (FR-AUTH)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from phero.domain.errors import NotFoundError
from phero.domain.values import Phone, UserRole


@dataclass(frozen=True, slots=True)
class Principal:
    """Authenticated caller identity extracted exclusively from a verified JWT."""

    user_id: UUID
    role: UserRole
    shop_id: UUID | None = None
    company_id: UUID | None = None

    def assert_company_access(self, target_company_id: UUID) -> None:
        """Enforce tenant isolation: another brand's company_id returns 404 (AT-11)."""
        if self.role == UserRole.ADMIN:
            return
        if self.role == UserRole.BRAND and self.company_id == target_company_id:
            return
        raise NotFoundError("Resource not found.")

    def assert_shop_access(self, target_shop_id: UUID) -> None:
        """Enforce shop isolation: another shop's id returns 404 (FR-AUTH-04)."""
        if self.role == UserRole.ADMIN:
            return
        if self.role == UserRole.SHOPKEEPER and self.shop_id == target_shop_id:
            return
        raise NotFoundError("Resource not found.")


@dataclass(frozen=True, slots=True)
class UserRecord:
    """Application-level user record."""

    id: UUID
    role: UserRole
    display_name: str
    phone: str | None
    email: str | None
    password_hash: str | None
    company_id: UUID | None
    status: str = "active"


@dataclass(frozen=True, slots=True)
class OtpChallengeRecord:
    """Persisted OTP login challenge (code stored HMAC-hashed, never plaintext)."""

    id: UUID
    phone: str
    code_hash: str
    expires_at: datetime
    attempts: int
    consumed_at: datetime | None
    created_at: datetime


class AuthRepository(Protocol):
    """Port for loading users, shop ownership, and OTP challenges."""

    async def get_user_by_id(self, user_id: UUID) -> UserRecord | None: ...

    async def get_user_by_phone(self, phone: Phone) -> UserRecord | None: ...

    async def get_user_by_email(self, email: str) -> UserRecord | None: ...

    async def create_user(self, user: UserRecord) -> UserRecord: ...

    async def get_shop_id_for_owner(self, user_id: UUID) -> UUID | None: ...

    async def create_otp_challenge(self, challenge: OtpChallengeRecord) -> OtpChallengeRecord: ...

    async def get_latest_otp_challenge(self, phone: Phone) -> OtpChallengeRecord | None: ...

    async def increment_otp_attempts(self, challenge_id: UUID) -> int: ...

    async def mark_otp_consumed(self, challenge_id: UUID, consumed_at: datetime) -> None: ...


class PasswordHasher(Protocol):
    """Port for password hashing and constant-time verification (Argon2id in prod)."""

    def hash(self, plain: str) -> str: ...

    def verify(self, plain: str, hashed: str) -> bool: ...


class OtpHasher(Protocol):
    """Port for 6-digit OTP generation and HMAC-SHA256 verification."""

    def generate_code(self) -> str: ...

    def hash_code(self, challenge_id: UUID, code: str) -> str: ...

    def verify_code(self, challenge_id: UUID, code: str, expected_hash: str) -> bool: ...


class TokenService(Protocol):
    """Port for issuing and verifying JWT access tokens."""

    def issue(self, principal: Principal, *, ttl_min: int) -> str: ...

    def verify(self, token: str) -> Principal: ...
