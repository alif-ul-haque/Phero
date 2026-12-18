"""Authentication use cases: shopkeeper OTP, email/password login, and /me profile (FR-AUTH)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from phero.application.ports.auth import (
    AuthRepository,
    OtpChallengeRecord,
    OtpHasher,
    PasswordHasher,
    Principal,
    TokenService,
    UserRecord,
)
from phero.application.ports.sms import SmsMessage, SmsSender
from phero.application.rate_limit import RateLimiter
from phero.domain.errors import UnauthorizedError, ValidationError
from phero.domain.values import Phone, UserRole

OTP_TTL_SECONDS = 300
OTP_MAX_ATTEMPTS = 5


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _parse_phone(raw_phone: str) -> Phone:
    try:
        return Phone(raw_phone)
    except ValueError as exc:
        raise ValidationError(
            "Invalid Bangladesh mobile phone number.",
            code="INVALID_PHONE",
            title="Invalid phone number",
        ) from exc


@dataclass(frozen=True, slots=True)
class OtpChallengeIssued:
    """Result of requesting a shopkeeper login OTP."""

    challenge_id: UUID
    expires_in_s: int
    simulated: bool
    simulated_code: str | None


@dataclass(frozen=True, slots=True)
class UserProfileView:
    """Authenticated user's profile and tenant scope."""

    id: UUID
    role: UserRole
    display_name: str
    phone: str | None
    email: str | None
    shop_id: UUID | None
    company_id: UUID | None


@dataclass(frozen=True, slots=True)
class AuthSession:
    """Issued JWT access token paired with the authenticated user profile."""

    access_token: str
    expires_in_s: int
    user: UserProfileView


class RequestOtp:
    """Generate and deliver a 6-digit login OTP for a registered shopkeeper phone (FR-AUTH-01)."""

    def __init__(
        self,
        *,
        auth_repo: AuthRepository,
        otp_hasher: OtpHasher,
        sms_sender: SmsSender,
        expose_simulated_code: bool,
        limiter: RateLimiter,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._auth_repo = auth_repo
        self._otp_hasher = otp_hasher
        self._sms_sender = sms_sender
        self._limiter = limiter
        self._expose_simulated_code = expose_simulated_code
        self._clock = clock

    async def execute(self, raw_phone: str) -> OtpChallengeIssued:
        phone = _parse_phone(raw_phone)
        self._limiter.use(phone.e164)
        user = await self._auth_repo.get_user_by_phone(phone)
        if user is None or user.role != UserRole.SHOPKEEPER or user.status != "active":
            raise UnauthorizedError(
                "No active shopkeeper account found for this phone number.",
                code="INVALID_CREDENTIALS",
                title="Authentication failed",
            )

        now = self._clock()
        challenge_id = uuid4()
        code = self._otp_hasher.generate_code()
        code_hash = self._otp_hasher.hash_code(challenge_id, code)
        challenge = OtpChallengeRecord(
            id=challenge_id,
            phone=phone.e164,
            code_hash=code_hash,
            expires_at=now + timedelta(seconds=OTP_TTL_SECONDS),
            attempts=0,
            consumed_at=None,
            created_at=now,
        )
        await self._auth_repo.create_otp_challenge(challenge)

        sms_result = await self._sms_sender.send(
            SmsMessage(
                to=phone,
                body=f"ফেরো লগইন কোড: {code} (৫ মিনিটের জন্য বৈধ)।",
                idempotency_key=f"otp:{challenge_id}",
            )
        )
        simulated = self._expose_simulated_code and sms_result.simulated
        return OtpChallengeIssued(
            challenge_id=challenge_id,
            expires_in_s=OTP_TTL_SECONDS,
            simulated=simulated,
            simulated_code=code if simulated else None,
        )


class VerifyOtp:
    """Verify a shopkeeper 6-digit OTP and issue a scoped JWT (FR-AUTH-01/03)."""

    def __init__(
        self,
        *,
        auth_repo: AuthRepository,
        otp_hasher: OtpHasher,
        token_service: TokenService,
        jwt_ttl_min: int,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._auth_repo = auth_repo
        self._otp_hasher = otp_hasher
        self._token_service = token_service
        self._jwt_ttl_min = jwt_ttl_min
        self._clock = clock

    async def execute(self, raw_phone: str, code: str) -> AuthSession:
        phone = _parse_phone(raw_phone)
        challenge = await self._auth_repo.get_latest_otp_challenge(phone)
        if challenge is None:
            raise UnauthorizedError(
                "No active OTP challenge found for this phone number.",
                code="OTP_INVALID",
                title="Invalid OTP",
            )

        now = self._clock()
        if challenge.consumed_at is not None:
            raise UnauthorizedError(
                "This OTP code has already been used.",
                code="OTP_CONSUMED",
                title="OTP already used",
            )
        if now >= challenge.expires_at:
            raise UnauthorizedError(
                "This OTP code has expired. Request a new code.",
                code="OTP_EXPIRED",
                title="OTP expired",
            )
        if challenge.attempts >= OTP_MAX_ATTEMPTS:
            raise UnauthorizedError(
                "Maximum OTP verification attempts exceeded. Request a new code.",
                code="OTP_MAX_ATTEMPTS",
                title="Too many OTP attempts",
            )

        if not self._otp_hasher.verify_code(challenge.id, code.strip(), challenge.code_hash):
            await self._auth_repo.increment_otp_attempts(challenge.id)
            raise UnauthorizedError(
                "Invalid OTP code.",
                code="OTP_INVALID",
                title="Invalid OTP",
            )

        user = await self._auth_repo.get_user_by_phone(phone)
        if user is None or user.role != UserRole.SHOPKEEPER or user.status != "active":
            raise UnauthorizedError(
                "Account is not active.",
                code="INVALID_CREDENTIALS",
                title="Authentication failed",
            )

        await self._auth_repo.mark_otp_consumed(challenge.id, now)
        shop_id = await self._auth_repo.get_shop_id_for_owner(user.id)
        principal = Principal(user_id=user.id, role=user.role, shop_id=shop_id, company_id=None)
        token = self._token_service.issue(principal, ttl_min=self._jwt_ttl_min)
        return AuthSession(
            access_token=token,
            expires_in_s=self._jwt_ttl_min * 60,
            user=_to_profile(user, shop_id=shop_id),
        )


class LoginWithPassword:
    """Email + Argon2 password login for brand/PRO and admin users (FR-AUTH-02/03)."""

    def __init__(
        self,
        *,
        auth_repo: AuthRepository,
        password_hasher: PasswordHasher,
        token_service: TokenService,
        jwt_ttl_min: int,
    ) -> None:
        self._auth_repo = auth_repo
        self._password_hasher = password_hasher
        self._token_service = token_service
        self._jwt_ttl_min = jwt_ttl_min

    async def execute(self, email: str, password: str) -> AuthSession:
        user = await self._auth_repo.get_user_by_email(email.strip().lower())
        if (
            user is None
            or user.status != "active"
            or user.role not in (UserRole.BRAND, UserRole.ADMIN)
            or not user.password_hash
            or not self._password_hasher.verify(password, user.password_hash)
        ):
            raise UnauthorizedError(
                "Invalid email or password.",
                code="INVALID_CREDENTIALS",
                title="Authentication failed",
            )

        principal = Principal(
            user_id=user.id,
            role=user.role,
            shop_id=None,
            company_id=user.company_id,
        )
        token = self._token_service.issue(principal, ttl_min=self._jwt_ttl_min)
        return AuthSession(
            access_token=token,
            expires_in_s=self._jwt_ttl_min * 60,
            user=_to_profile(user, shop_id=None),
        )


class GetCurrentProfile:
    """Load the authenticated user's profile and scope from the verified Principal."""

    def __init__(self, *, auth_repo: AuthRepository) -> None:
        self._auth_repo = auth_repo

    async def execute(self, principal: Principal) -> UserProfileView:
        user = await self._auth_repo.get_user_by_id(principal.user_id)
        if user is None or user.status != "active":
            raise UnauthorizedError(
                "User account is no longer active.",
                code="UNAUTHORIZED",
                title="Authentication required",
            )
        shop_id = principal.shop_id
        if shop_id is None and user.role == UserRole.SHOPKEEPER:
            shop_id = await self._auth_repo.get_shop_id_for_owner(user.id)
        return _to_profile(user, shop_id=shop_id)


def _to_profile(user: UserRecord, *, shop_id: UUID | None) -> UserProfileView:
    return UserProfileView(
        id=user.id,
        role=user.role,
        display_name=user.display_name,
        phone=user.phone,
        email=user.email,
        shop_id=shop_id,
        company_id=user.company_id,
    )
