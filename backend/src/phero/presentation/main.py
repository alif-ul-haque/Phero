"""FastAPI application factory with lifespan, middleware, and RFC 9457 error handling."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from phero.config import Settings
from phero.container import Container
from phero.presentation.api.health import router as health_router
from phero.presentation.api.local_storage import router as local_storage_router
from phero.presentation.api.v1 import router as v1_router
from phero.presentation.errors import register_exception_handlers

OPENAPI_TAGS: list[dict[str, str]] = [
    {"name": "health", "description": "Liveness (/healthz) and readiness (/readyz) probes."},
    {"name": "auth", "description": "Shopkeeper OTP login, Argon2 email login, JWT, and /me."},
    {"name": "shops", "description": "Partner mudi shop onboarding and self-profile."},
    {"name": "collectors", "description": "Collector lookup, registration, and Picker Passport."},
    {"name": "dropoffs", "description": "Drop-off upload, SSE agent stream, reads, and retakes."},
    {
        "name": "admin",
        "description": "Operations overview, reviews, bins, pickup routes, accounts.",
    },
    {"name": "ledger", "description": "Append-only hash-chained ledger browse and public verify."},
    {"name": "brand", "description": "Brand EPR progress, PDF/CSV reports, Q&A, and share links."},
    {"name": "audit", "description": "Public read-only auditor views via hashed share links."},
    {"name": "meta", "description": "Active ONNX model versions, checksums, and runtime info."},
]


def create_app(
    *,
    settings: Settings | None = None,
    container: Container | None = None,
) -> FastAPI:
    """Construct and wire the Phero FastAPI application."""
    resolved_settings = settings or (container.settings if container is not None else Settings())
    resolved_container = container or Container.from_settings(resolved_settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = resolved_settings
        app.state.container = resolved_container
        await resolved_container.startup()
        resolved_container.start_agent_recovery()
        try:
            yield
        finally:
            await resolved_container.shutdown()

    application = FastAPI(
        title="Phero API",
        version="1.0.0",
        description=(
            "Verification-first multi-agent EPR plastic collection API "
            "(Bangladesh 2026 EPR Guideline, S.R.O. No. 293-Act/2026)."
        ),
        openapi_tags=OPENAPI_TAGS,
        lifespan=lifespan,
    )

    # Pre-attach state so direct test invocations without ASGI lifespan still find settings.
    application.state.settings = resolved_settings
    application.state.container = resolved_container

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def request_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.clear_contextvars()
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        if resolved_settings.app_env == "prod":
            # Browsers then refuse plain HTTP for a year (NFR-SEC-01).
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(v1_router)
    application.include_router(local_storage_router)

    return application


app = create_app()
