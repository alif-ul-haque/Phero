"""Composition root wiring settings and concrete infrastructure adapters."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from phero.application.ports.assistant import EprAssistant, QaLogRepository
from phero.application.ports.auth import (
    AuthRepository,
    OtpHasher,
    PasswordHasher,
    TokenService,
)
from phero.application.ports.brand_queries import BrandQueryRepository
from phero.application.ports.dropoff_queries import DropoffQueryRepository
from phero.application.ports.integrity_queries import IntegrityQueryRepository
from phero.application.ports.logistics import (
    LogisticsQueryRepository,
    PickupRepository,
    RouteSolver,
)
from phero.application.ports.network import (
    CollectorRepository,
    CompanyRepository,
    ShopRepository,
)
from phero.application.ports.passport import PassportQueryRepository
from phero.application.ports.payout import PayoutProvider
from phero.application.ports.pipeline import (
    AgentTelemetryRepository,
    DropoffPipeline,
    ImageSanitizer,
)
from phero.application.ports.readiness import CheckStatus, ReadinessCheck
from phero.application.ports.reports import EprReportPdfRenderer, ReportNarrator
from phero.application.ports.share_links import ShareLinkRepository
from phero.application.ports.sms import SmsSender
from phero.application.ports.storage import ObjectStorage
from phero.application.ports.uow import UnitOfWork
from phero.application.rate_limit import RateLimiter
from phero.application.use_cases.ask_epr import AskEprAssistant
from phero.application.use_cases.auth import (
    GetCurrentProfile,
    LoginWithPassword,
    RequestOtp,
    VerifyOtp,
)
from phero.application.use_cases.bins import GetBinForecasts
from phero.application.use_cases.brand_progress import (
    GetBrandProgress,
    GetBrandShops,
    GetBrandSkus,
    GetBrandTrend,
)
from phero.application.use_cases.dropoff_reads import (
    GetAdminOverview,
    GetDropoffDetail,
    ListDropoffs,
)
from phero.application.use_cases.dropoffs import AuthorizeDropoffAccess, SubmitDropoff
from phero.application.use_cases.epr_reports import GenerateEprReport
from phero.application.use_cases.ledger import ListLedgerEntries, VerifyLedger
from phero.application.use_cases.network import (
    ApplyShop,
    CreateBrandUser,
    CreateCompany,
    DecideShop,
    FindCollectors,
    GetMyShop,
    ListAdminShops,
    RegisterCollector,
)
from phero.application.use_cases.outbox_processor import ProcessOutboxBatch
from phero.application.use_cases.passport import (
    GetPickerPassport,
    GetShareablePickerPassport,
)
from phero.application.use_cases.payouts import ExecutePayout
from phero.application.use_cases.pickups import (
    CollectPickup,
    DeliverPickup,
    ListPickupRoutes,
    PlanPickupRoute,
)
from phero.application.use_cases.reviews import (
    ListHeldReviews,
    ReviewDropoff,
    SubmitRetake,
)
from phero.application.use_cases.share_links import (
    CreateShareLink,
    GetAuditDropoffDetail,
    GetAuditOverview,
    ListShareLinks,
    RevokeShareLink,
)
from phero.config import Settings
from phero.domain.services.integrity import IntegrityLimits
from phero.domain.services.plausibility import PlausibilityLimits
from phero.infrastructure.ai.agent.dropoff import DropoffNodes, DropoffRules
from phero.infrastructure.ai.agent.epr import EprNodes, LangGraphEprAssistant
from phero.infrastructure.ai.agent.epr.narrative import LlmReportNarrator
from phero.infrastructure.ai.agent.executor import DropoffAgentExecutor
from phero.infrastructure.ai.agent.memory import postgres_checkpointer
from phero.infrastructure.ai.models import (
    LazyEmbedder,
    open_brand_recognizer,
    open_detector,
    open_llm,
    open_scale_reader,
)
from phero.infrastructure.ai.models.manifest import ModelsReadinessCheck
from phero.infrastructure.ai.tools.clauses import HybridClauseRetriever
from phero.infrastructure.ai.tools.epr_facts import EprFacts
from phero.infrastructure.ai.tools.integrity import RuleIntegrityChecker
from phero.infrastructure.ai.tools.quality import OpenCvQualityGate
from phero.infrastructure.ai.tools.weights import SqlWeightTableSource
from phero.infrastructure.auth import Argon2PasswordHasher, HmacOtpHasher, PyJwtTokenService
from phero.infrastructure.db.repositories.assistant import (
    SqlAlchemyLlmCache,
    SqlAlchemyQaLogRepository,
)
from phero.infrastructure.db.repositories.auth import SqlAlchemyAuthRepository
from phero.infrastructure.db.repositories.brand_queries import SqlAlchemyBrandQueryRepository
from phero.infrastructure.db.repositories.clauses import SqlAlchemyClauseIndex
from phero.infrastructure.db.repositories.dropoff_queries import (
    SqlAlchemyDropoffQueryRepository,
)
from phero.infrastructure.db.repositories.integrity import SqlAlchemyIntegrityHistory
from phero.infrastructure.db.repositories.integrity_queries import (
    SqlAlchemyIntegrityQueryRepository,
)
from phero.infrastructure.db.repositories.logistics import (
    SqlAlchemyLogisticsQueryRepository,
    SqlAlchemyPickupRepository,
)
from phero.infrastructure.db.repositories.network import (
    SqlAlchemyCollectorRepository,
    SqlAlchemyCompanyRepository,
    SqlAlchemyShopRepository,
)
from phero.infrastructure.db.repositories.passport import SqlAlchemyPassportQueryRepository
from phero.infrastructure.db.repositories.share_links import SqlAlchemyShareLinkRepository
from phero.infrastructure.db.repositories.telemetry import SqlAlchemyAgentTelemetryRepository
from phero.infrastructure.db.run_lock import PostgresRunLock
from phero.infrastructure.db.session import create_engine, create_session_factory
from phero.infrastructure.db.uow import SqlAlchemyUnitOfWork
from phero.infrastructure.logging import configure_logging
from phero.infrastructure.logistics import CapacitatedRouteSolver
from phero.infrastructure.payout import (
    BkashSandboxPayoutProvider,
    CompositePayoutProvider,
    SimulatedPayoutProvider,
    VoucherPayoutProvider,
)
from phero.infrastructure.pipeline_stub import NoopDropoffPipeline
from phero.infrastructure.reports import FpdfEprReportPdfRenderer
from phero.infrastructure.sms.console import ConsoleSmsSender
from phero.infrastructure.sms.twilio import TwilioSmsSender
from phero.infrastructure.storage.image_sanitizer import PillowImageSanitizer
from phero.infrastructure.storage.local import LocalDiskStorage
from phero.infrastructure.storage.s3 import S3ObjectStorage
from phero.infrastructure.storage.signed_links import SignedLinks


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Container:
    """Dependency container owned by the FastAPI application lifespan."""

    settings: Settings
    auth_repo: AuthRepository
    shop_repo: ShopRepository
    collector_repo: CollectorRepository
    company_repo: CompanyRepository
    dropoff_query_repo: DropoffQueryRepository
    brand_query_repo: BrandQueryRepository
    passport_query_repo: PassportQueryRepository
    share_link_repo: ShareLinkRepository
    logistics_query_repo: LogisticsQueryRepository
    pickup_repo: PickupRepository
    route_solver: RouteSolver
    integrity_query_repo: IntegrityQueryRepository
    uow_factory: Callable[[], UnitOfWork]
    telemetry_repo: AgentTelemetryRepository
    storage: ObjectStorage
    image_sanitizer: ImageSanitizer
    pipeline: DropoffPipeline
    password_hasher: PasswordHasher
    otp_hasher: OtpHasher
    token_service: TokenService
    sms_sender: SmsSender
    payout_provider: PayoutProvider
    report_pdf_renderer: EprReportPdfRenderer
    assistant: EprAssistant
    qa_log: QaLogRepository
    question_limiter: RateLimiter
    otp_limiter: RateLimiter
    login_limiter: RateLimiter
    upload_limiter: RateLimiter
    report_narrator: ReportNarrator | None = None
    readiness_checks: dict[str, ReadinessCheck] = field(default_factory=dict)
    clock: Callable[[], datetime] = _utc_now
    sse_poll_interval_s: float = 0.25
    sse_max_polls: int = 120
    photo_links: SignedLinks | None = None
    _engine: AsyncEngine | None = None
    _agent: DropoffAgentExecutor | None = None
    is_started: bool = False

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        readiness_checks: dict[str, ReadinessCheck] | None = None,
        auth_repo: AuthRepository | None = None,
        shop_repo: ShopRepository | None = None,
        collector_repo: CollectorRepository | None = None,
        company_repo: CompanyRepository | None = None,
        dropoff_query_repo: DropoffQueryRepository | None = None,
        brand_query_repo: BrandQueryRepository | None = None,
        passport_query_repo: PassportQueryRepository | None = None,
        share_link_repo: ShareLinkRepository | None = None,
        logistics_query_repo: LogisticsQueryRepository | None = None,
        pickup_repo: PickupRepository | None = None,
        route_solver: RouteSolver | None = None,
        integrity_query_repo: IntegrityQueryRepository | None = None,
        uow_factory: Callable[[], UnitOfWork] | None = None,
        telemetry_repo: AgentTelemetryRepository | None = None,
        storage: ObjectStorage | None = None,
        image_sanitizer: ImageSanitizer | None = None,
        pipeline: DropoffPipeline | None = None,
        password_hasher: PasswordHasher | None = None,
        otp_hasher: OtpHasher | None = None,
        token_service: TokenService | None = None,
        sms_sender: SmsSender | None = None,
        payout_provider: PayoutProvider | None = None,
        report_pdf_renderer: EprReportPdfRenderer | None = None,
        assistant: EprAssistant | None = None,
        qa_log: QaLogRepository | None = None,
        report_narrator: ReportNarrator | None = None,
        clock: Callable[[], datetime] = _utc_now,
        sse_poll_interval_s: float = 0.25,
        sse_max_polls: int = 120,
    ) -> Container:
        """Build the application container from Settings with optional port overrides."""
        engine: AsyncEngine | None = None
        session_factory: async_sessionmaker[AsyncSession] | None = None

        def _get_session_factory() -> async_sessionmaker[AsyncSession]:
            nonlocal engine, session_factory
            if session_factory is None:
                engine = create_engine(settings.database_url)
                session_factory = create_session_factory(engine)
            return session_factory

        resolved_auth_repo = auth_repo or SqlAlchemyAuthRepository(_get_session_factory())
        resolved_shop_repo = shop_repo or SqlAlchemyShopRepository(_get_session_factory())
        resolved_collector_repo = collector_repo or SqlAlchemyCollectorRepository(
            _get_session_factory()
        )
        resolved_company_repo = company_repo or SqlAlchemyCompanyRepository(_get_session_factory())
        resolved_dropoff_query_repo = dropoff_query_repo or SqlAlchemyDropoffQueryRepository(
            _get_session_factory()
        )
        resolved_brand_query_repo = brand_query_repo or SqlAlchemyBrandQueryRepository(
            _get_session_factory()
        )
        resolved_passport_query_repo = passport_query_repo or SqlAlchemyPassportQueryRepository(
            _get_session_factory()
        )
        resolved_share_link_repo = share_link_repo or SqlAlchemyShareLinkRepository(
            _get_session_factory()
        )
        resolved_logistics_query_repo = logistics_query_repo or SqlAlchemyLogisticsQueryRepository(
            _get_session_factory()
        )
        resolved_pickup_repo = pickup_repo or SqlAlchemyPickupRepository(_get_session_factory())
        resolved_integrity_query_repo = integrity_query_repo or SqlAlchemyIntegrityQueryRepository(
            _get_session_factory()
        )
        resolved_telemetry_repo = telemetry_repo or SqlAlchemyAgentTelemetryRepository(
            _get_session_factory()
        )

        if uow_factory is not None:
            resolved_uow_factory = uow_factory
        else:
            sf = _get_session_factory()

            def _make_uow() -> UnitOfWork:
                return SqlAlchemyUnitOfWork(sf)

            resolved_uow_factory = _make_uow

        if storage is not None:
            resolved_storage: ObjectStorage = storage
        elif settings.app_env in ("test", "offline") or not settings.s3_endpoint:
            resolved_storage = LocalDiskStorage(
                root_dir=Path(tempfile.gettempdir()) / "phero-photos",
                secret=settings.jwt_secret,
            )
        else:
            resolved_storage = S3ObjectStorage(
                endpoint_url=settings.s3_endpoint,
                bucket=settings.s3_bucket,
                access_key=settings.s3_access_key,
                secret_key=settings.s3_secret_key,
                link_secret=settings.jwt_secret,
            )

        if payout_provider is not None:
            resolved_payout: PayoutProvider = payout_provider
        else:
            mobile_provider: PayoutProvider = (
                BkashSandboxPayoutProvider(
                    base_url=settings.bkash_base_url,
                    app_key=settings.bkash_app_key,
                    app_secret=settings.bkash_app_secret,
                    username=settings.bkash_username,
                    password=settings.bkash_password,
                )
                if settings.payout_provider == "bkash_sandbox"
                else SimulatedPayoutProvider()
            )
            resolved_payout = CompositePayoutProvider(
                mobile_money_provider=mobile_provider,
                voucher_provider=VoucherPayoutProvider(),
            )

        if sms_sender is not None:
            resolved_sms: SmsSender = sms_sender
        elif settings.sms_provider == "twilio":
            resolved_sms = TwilioSmsSender(
                account_sid=settings.twilio_account_sid,
                auth_token=settings.twilio_auth_token,
                from_number=settings.twilio_from,
            )
        else:
            resolved_sms = ConsoleSmsSender()

        if assistant is None:
            llm = open_llm(settings, SqlAlchemyLlmCache(_get_session_factory()))
            assistant = LangGraphEprAssistant(
                EprNodes(
                    llm=llm,
                    retriever=HybridClauseRetriever(
                        SqlAlchemyClauseIndex(_get_session_factory()), LazyEmbedder(settings)
                    ),
                    facts=EprFacts(
                        resolved_brand_query_repo,
                        epr_year_start=settings.epr_year_start,
                        clock=clock,
                    ),
                    writes=settings.llm_writes,
                ),
                budget_s=settings.qa_budget_s,
                recorder=SqlAlchemyAgentTelemetryRepository(_get_session_factory()),
            )
            # The stored answers are in PostgreSQL, so containers built on fakes keep the template.
            if report_narrator is None and uow_factory is None and settings.app_env != "test":
                report_narrator = LlmReportNarrator(llm, budget_s=settings.report_llm_budget_s)

        default_readiness: dict[str, ReadinessCheck] = (
            {"models": ModelsReadinessCheck(settings)} if settings.app_env != "test" else {}
        )
        container = cls(
            settings=settings,
            auth_repo=resolved_auth_repo,
            shop_repo=resolved_shop_repo,
            collector_repo=resolved_collector_repo,
            company_repo=resolved_company_repo,
            dropoff_query_repo=resolved_dropoff_query_repo,
            brand_query_repo=resolved_brand_query_repo,
            passport_query_repo=resolved_passport_query_repo,
            share_link_repo=resolved_share_link_repo,
            logistics_query_repo=resolved_logistics_query_repo,
            pickup_repo=resolved_pickup_repo,
            route_solver=route_solver or CapacitatedRouteSolver(),
            integrity_query_repo=resolved_integrity_query_repo,
            uow_factory=resolved_uow_factory,
            telemetry_repo=resolved_telemetry_repo,
            storage=resolved_storage,
            image_sanitizer=image_sanitizer or PillowImageSanitizer(),
            pipeline=pipeline or NoopDropoffPipeline(),
            password_hasher=password_hasher or Argon2PasswordHasher(),
            otp_hasher=otp_hasher or HmacOtpHasher(secret=settings.jwt_secret),
            token_service=token_service
            or PyJwtTokenService(secret=settings.jwt_secret, clock=clock),
            sms_sender=resolved_sms,
            payout_provider=resolved_payout,
            report_pdf_renderer=report_pdf_renderer or FpdfEprReportPdfRenderer(),
            assistant=assistant,
            qa_log=qa_log or SqlAlchemyQaLogRepository(_get_session_factory()),
            question_limiter=RateLimiter(limit=settings.qa_questions_per_min),
            otp_limiter=RateLimiter(limit=settings.otp_per_min),
            login_limiter=RateLimiter(limit=settings.logins_per_min),
            upload_limiter=RateLimiter(limit=settings.uploads_per_min),
            report_narrator=report_narrator,
            readiness_checks=(
                dict(readiness_checks) if readiness_checks is not None else default_readiness
            ),
            clock=clock,
            sse_poll_interval_s=sse_poll_interval_s,
            sse_max_polls=sse_max_polls,
            photo_links=resolved_storage if isinstance(resolved_storage, SignedLinks) else None,
            _engine=engine,
        )
        # The agent saves its memory in PostgreSQL, so containers built on fakes keep the stub.
        if pipeline is None and uow_factory is None and settings.app_env != "test":
            container._use_dropoff_agent(_get_session_factory())
        return container

    def _use_dropoff_agent(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Replace the pipeline stub with the LangGraph agent (AG-03)."""
        assert self._engine is not None
        settings = self.settings
        nodes = DropoffNodes(
            quality_gate=OpenCvQualityGate(
                self.storage,
                sharpness_min=settings.quality_sharpness_min,
                brightness_min=settings.quality_brightness_min,
                mat_required=settings.mat_required,
            ),
            detector=open_detector(settings, self.storage),
            brand_recognizer=open_brand_recognizer(settings, self.storage, session_factory),
            weight_tables=SqlWeightTableSource(session_factory),
            integrity_checker=RuleIntegrityChecker(
                storage=self.storage,
                history=SqlAlchemyIntegrityHistory(session_factory),
                shop_repo=self.shop_repo,
                collector_repo=self.collector_repo,
                limits=IntegrityLimits(
                    phash_block_max=settings.phash_block_max,
                    phash_hold_max=settings.phash_hold_max,
                    gps_radius_m=settings.gps_radius_m,
                    velocity_collector_day=settings.velocity_collector_day,
                    velocity_shop_hour=settings.velocity_shop_hour,
                    exif_max_skew=timedelta(minutes=settings.exif_max_skew_min),
                    mat_min_covered=settings.mat_min_covered,
                ),
            ),
            scale_reader=open_scale_reader(settings, self.storage),
            uow_factory=self.uow_factory,
            execute_payout=self.execute_payout_use_case(),
            rules=DropoffRules(
                max_retakes=settings.max_retakes,
                plausibility=PlausibilityLimits(
                    min_ratio=settings.plausibility_min,
                    max_ratio=settings.plausibility_max,
                    full_batch_max_kg=settings.full_batch_max_kg,
                ),
                unknown_share_warn=settings.unknown_share_warn,
                scale_tolerance=settings.scale_tolerance,
            ),
            clock=self.clock,
        )
        self._agent = DropoffAgentExecutor(
            nodes=nodes,
            open_memory=lambda: postgres_checkpointer(settings.database_url),
            uow_factory=self.uow_factory,
            shop_repo=self.shop_repo,
            collector_repo=self.collector_repo,
            recorder=SqlAlchemyAgentTelemetryRepository(session_factory),
            lock=PostgresRunLock(self._engine),
        )
        self.pipeline = self._agent

    def start_agent_recovery(self) -> None:
        """Continue drop-offs that a restart cut off. Called by the API, not by the worker."""
        if self._agent is not None:
            self._agent.start_sweeper()

    async def startup(self) -> None:
        """Initialize long-lived resources."""
        configure_logging(self.settings.log_level)
        self.is_started = True

    async def shutdown(self) -> None:
        """Release long-lived resources cleanly."""
        self.is_started = False
        if self._agent is not None:
            await self._agent.close()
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

    # Auth use cases (BE-03)
    def request_otp_use_case(self) -> RequestOtp:
        return RequestOtp(
            auth_repo=self.auth_repo,
            otp_hasher=self.otp_hasher,
            sms_sender=self.sms_sender,
            expose_simulated_code=self.settings.sms_provider == "console",
            limiter=self.otp_limiter,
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

    # Network use cases (BE-04)
    def apply_shop_use_case(self) -> ApplyShop:
        return ApplyShop(
            shop_repo=self.shop_repo,
            auth_repo=self.auth_repo,
            commission_bdt_per_kg=self.settings.commission_tk_per_kg,
            clock=self.clock,
        )

    def get_my_shop_use_case(self) -> GetMyShop:
        return GetMyShop(shop_repo=self.shop_repo)

    def list_admin_shops_use_case(self) -> ListAdminShops:
        return ListAdminShops(shop_repo=self.shop_repo)

    def decide_shop_use_case(self) -> DecideShop:
        return DecideShop(shop_repo=self.shop_repo, clock=self.clock)

    def find_collectors_use_case(self) -> FindCollectors:
        return FindCollectors(collector_repo=self.collector_repo)

    def register_collector_use_case(self) -> RegisterCollector:
        return RegisterCollector(
            shop_repo=self.shop_repo,
            collector_repo=self.collector_repo,
            daily_cap_kg=self.settings.daily_cap_kg,
            clock=self.clock,
        )

    def create_company_use_case(self) -> CreateCompany:
        return CreateCompany(company_repo=self.company_repo, clock=self.clock)

    def create_brand_user_use_case(self) -> CreateBrandUser:
        return CreateBrandUser(
            company_repo=self.company_repo,
            auth_repo=self.auth_repo,
            password_hasher=self.password_hasher,
        )

    # Drop-off use cases (BE-05)
    def submit_dropoff_use_case(self) -> SubmitDropoff:
        return SubmitDropoff(
            uow_factory=self.uow_factory,
            shop_repo=self.shop_repo,
            collector_repo=self.collector_repo,
            storage=self.storage,
            image_sanitizer=self.image_sanitizer,
            clock=self.clock,
        )

    def authorize_dropoff_use_case(self) -> AuthorizeDropoffAccess:
        return AuthorizeDropoffAccess(uow_factory=self.uow_factory)

    # Ledger use cases (BE-06)
    def list_ledger_entries_use_case(self) -> ListLedgerEntries:
        return ListLedgerEntries(uow_factory=self.uow_factory)

    def verify_ledger_use_case(self) -> VerifyLedger:
        return VerifyLedger(uow_factory=self.uow_factory)

    # Drop-off read & admin overview use cases (BE-07)
    def get_dropoff_detail_use_case(self) -> GetDropoffDetail:
        return GetDropoffDetail(query_repo=self.dropoff_query_repo, storage=self.storage)

    def list_dropoffs_use_case(self) -> ListDropoffs:
        return ListDropoffs(query_repo=self.dropoff_query_repo, shop_repo=self.shop_repo)

    def get_admin_overview_use_case(self) -> GetAdminOverview:
        return GetAdminOverview(query_repo=self.dropoff_query_repo, clock=self.clock)

    # Human review & retake use cases (BE-08)
    def list_held_reviews_use_case(self) -> ListHeldReviews:
        return ListHeldReviews(query_repo=self.dropoff_query_repo, storage=self.storage)

    def review_dropoff_use_case(self) -> ReviewDropoff:
        return ReviewDropoff(uow_factory=self.uow_factory, clock=self.clock)

    def submit_retake_use_case(self) -> SubmitRetake:
        return SubmitRetake(
            uow_factory=self.uow_factory,
            storage=self.storage,
            image_sanitizer=self.image_sanitizer,
            max_retakes=self.settings.max_retakes,
        )

    # Payout use case (BE-09)
    def execute_payout_use_case(self) -> ExecutePayout:
        return ExecutePayout(
            uow_factory=self.uow_factory,
            collector_repo=self.collector_repo,
            payout_provider=self.payout_provider,
            payout_tk_per_kg=self.settings.payout_tk_per_kg,
            commission_tk_per_kg=self.settings.commission_tk_per_kg,
            clock=self.clock,
        )

    # Outbox worker use case (BE-10)
    def process_outbox_batch_use_case(self) -> ProcessOutboxBatch:
        return ProcessOutboxBatch(
            uow_factory=self.uow_factory,
            collector_repo=self.collector_repo,
            sms_sender=self.sms_sender,
            execute_payout=self.execute_payout_use_case(),
        )

    # Picker Passport use cases (BE-11)
    def get_picker_passport_use_case(self) -> GetPickerPassport:
        return GetPickerPassport(
            collector_repo=self.collector_repo,
            passport_query_repo=self.passport_query_repo,
            clock=self.clock,
        )

    def get_shareable_picker_passport_use_case(self) -> GetShareablePickerPassport:
        return GetShareablePickerPassport(
            collector_repo=self.collector_repo,
            passport_query_repo=self.passport_query_repo,
            uow_factory=self.uow_factory,
            clock=self.clock,
        )

    # Brand EPR progress use cases (BE-12)
    def get_brand_progress_use_case(self) -> GetBrandProgress:
        return GetBrandProgress(brand_query_repo=self.brand_query_repo, clock=self.clock)

    def get_brand_trend_use_case(self) -> GetBrandTrend:
        return GetBrandTrend(brand_query_repo=self.brand_query_repo, clock=self.clock)

    def get_brand_shops_use_case(self) -> GetBrandShops:
        return GetBrandShops(brand_query_repo=self.brand_query_repo)

    def get_brand_skus_use_case(self) -> GetBrandSkus:
        return GetBrandSkus(brand_query_repo=self.brand_query_repo)

    # EPR compliance report use case (BE-13)
    def generate_epr_report_use_case(self) -> GenerateEprReport:
        return GenerateEprReport(
            brand_query_repo=self.brand_query_repo,
            uow_factory=self.uow_factory,
            pdf_renderer=self.report_pdf_renderer,
            narrator=self.report_narrator,
            clock=self.clock,
        )

    # EPR assistant use case (AG-06)
    def ask_epr_assistant_use_case(self) -> AskEprAssistant:
        return AskEprAssistant(
            assistant=self.assistant,
            brand_query_repo=self.brand_query_repo,
            qa_log=self.qa_log,
            limiter=self.question_limiter,
        )

    # Auditor share-link & public audit use cases (BE-14)
    def list_share_links_use_case(self) -> ListShareLinks:
        return ListShareLinks(share_link_repo=self.share_link_repo)

    def create_share_link_use_case(self) -> CreateShareLink:
        return CreateShareLink(
            share_link_repo=self.share_link_repo,
            brand_query_repo=self.brand_query_repo,
            clock=self.clock,
        )

    def revoke_share_link_use_case(self) -> RevokeShareLink:
        return RevokeShareLink(share_link_repo=self.share_link_repo, clock=self.clock)

    def get_audit_overview_use_case(self) -> GetAuditOverview:
        return GetAuditOverview(
            share_link_repo=self.share_link_repo,
            brand_query_repo=self.brand_query_repo,
            uow_factory=self.uow_factory,
            clock=self.clock,
        )

    def get_audit_dropoff_detail_use_case(self) -> GetAuditDropoffDetail:
        return GetAuditDropoffDetail(
            share_link_repo=self.share_link_repo,
            brand_query_repo=self.brand_query_repo,
            dropoff_query_repo=self.dropoff_query_repo,
            storage=self.storage,
            clock=self.clock,
        )

    # Logistics bin forecast use case (BE-15)
    def get_bin_forecasts_use_case(self) -> GetBinForecasts:
        return GetBinForecasts(
            logistics_query_repo=self.logistics_query_repo,
            clock=self.clock,
        )

    # Pickup & EoL routing use cases (BE-16)
    def plan_pickup_route_use_case(self) -> PlanPickupRoute:
        return PlanPickupRoute(
            logistics_query_repo=self.logistics_query_repo,
            pickup_repo=self.pickup_repo,
            route_solver=self.route_solver,
            clock=self.clock,
        )

    def list_pickup_routes_use_case(self) -> ListPickupRoutes:
        return ListPickupRoutes(pickup_repo=self.pickup_repo)

    def collect_pickup_use_case(self) -> CollectPickup:
        return CollectPickup(
            pickup_repo=self.pickup_repo,
            uow_factory=self.uow_factory,
            clock=self.clock,
        )

    def deliver_pickup_use_case(self) -> DeliverPickup:
        return DeliverPickup(
            pickup_repo=self.pickup_repo,
            uow_factory=self.uow_factory,
            clock=self.clock,
        )
