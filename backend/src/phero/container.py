"""Composition root wiring settings and concrete infrastructure adapters."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncEngine

from phero.application.ports.auth import (
    AuthRepository,
    OtpHasher,
    PasswordHasher,
    TokenService,
)
from phero.application.ports.readiness import CheckStatus, ReadinessCheck
from phero.application.ports.sms import SmsSender
from phero.application.use_cases.auth import (
    GetCurrentProfile,
    LoginWithPassword,
    RequestOtp,
    VerifyOtp,
)
from phero.config import Settings
from phero.infrastructure.auth import Argon2PasswordHasher, HmacOtpHasher, PyJwtTokenService
from phero.infrastructure.db.repositories.auth import SqlAlchemyAuthRepository
from phero.infrastructure.db.session import create_engine, create_session_factory
from phero.infrastructure.logging import configure_logging
from phero.infrastructure.sms.console import ConsoleSmsSender


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Container:
    """Dependency container owned by the FastAPI application lifespan."""

    settings: Settings
    auth_repo: AuthRepository
    password_hasher: PasswordHasher
    otp_hasher: OtpHasher
    token_service: TokenService
    sms_sender: SmsSender
    readiness_checks: dict[str, ReadinessCheck] = field(default_factory=dict)
    clock: Callable[[], datetime] = _utc_now
    _engine: AsyncEngine | None = None
    is_started: bool = False

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        readiness_checks: dict[str, ReadinessCheck] | None = None,
        auth_repo: AuthRepository | None = None,
        password_hasher: PasswordHasher | None = None,
        otp_hasher: OtpHasher | None = None,
        token_service: TokenService | None = None,
        sms_sender: SmsSender | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> Container:
        """Build the application container from Settings with optional port overrides."""
        engine: AsyncEngine | None = None
        resolved_auth_repo = auth_repo
        if resolved_auth_repo is None:
            engine = create_engine(settings.database_url)
            session_factory = create_session_factory(engine)
            resolved_auth_repo = SqlAlchemyAuthRepository(session_factory)

        return cls(
            settings=settings,
            auth_repo=resolved_auth_repo,
            password_hasher=password_hasher or Argon2PasswordHasher(),
            otp_hasher=otp_hasher or HmacOtpHasher(secret=settings.jwt_secret),
            token_service=token_service
            or PyJwtTokenService(secret=settings.jwt_secret, clock=clock),
            sms_sender=sms_sender or ConsoleSmsSender(),
            readiness_checks=dict(readiness_checks) if readiness_checks is not None else {},
            clock=clock,
            _engine=engine,
        )

    async def startup(self) -> None:
        """Initialize long-lived resources."""
        configure_logging(self.settings.log_level)
        self.is_started = True

    async def shutdown(self) -> None:
        """Release long-lived resources cleanly."""
        self.is_started = False
        if self._engine is not None:
            await self._engine.dispose()

    async def check_readiness(self) -> tuple[bool, dict[str, CheckStatus]]:
        """Run all registered readiness checks and return (all_ok, per_check_results)."""
        if not self.is_started:
            return False, {"lifespan": CheckStatus(ok=False, detail="Application not started")}

        results: dict[str, CheckStatus] = {}
        all_ok = True
        for name, probe in self.readiness_checks.items():
            try:
                status = await probe.check()
            except Exception as exc:  # pragma: no cover - defensive guard
                status = CheckStatus(ok=False, detail=str(exc))
            results[name] = status
            if not status.ok:
                all_ok = False
        return all_ok, results

    def request_otp_use_case(self) -> RequestOtp:
        return RequestOtp(
            auth_repo=self.auth_repo,
            otp_hasher=self.otp_hasher,
            sms_sender=self.sms_sender,
            expose_simulated_code=self.settings.sms_provider == "console",
            clock=self.clock,
        )

    def verify_otp_use_case(self) -> VerifyOtp:
        return VerifyOtp(
            auth_repo=self.auth_repo,
            otp_hasher=self.otp_hasher,
            token_service=self.token_service,
            jwt_ttl_min=self.settings.jwt_ttl_min,
            clock=self.clock,
        )

    def login_use_case(self) -> LoginWithPassword:
        return LoginWithPassword(
            auth_repo=self.auth_repo,
            password_hasher=self.password_hasher,
            token_service=self.token_service,
            jwt_ttl_min=self.settings.jwt_ttl_min,
        )

    def get_profile_use_case(self) -> GetCurrentProfile:
        return GetCurrentProfile(auth_repo=self.auth_repo)
