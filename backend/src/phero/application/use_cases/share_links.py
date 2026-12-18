"""Auditor share-link management and public read-only audit use cases (BE-14, FR-LED-06)."""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from phero.application.ports.auth import Principal
from phero.application.ports.brand_queries import BrandQueryRepository
from phero.application.ports.dropoff_queries import DropoffQueryRepository, DropoffSummaryView
from phero.application.ports.share_links import ShareLinkRecord, ShareLinkRepository
from phero.application.ports.storage import ObjectStorage
from phero.application.ports.uow import UnitOfWork
from phero.application.use_cases.brand_progress import GetBrandProgress, resolve_brand_company_id
from phero.application.use_cases.dropoff_reads import (
    PRESIGN_TTL_S,
    DropoffDetailWithUrls,
    PresignedImageView,
)
from phero.domain.errors import NotFoundError, ValidationError
from phero.domain.services.epr_progress import CategoryProgressMetrics

MAX_SHARE_LINK_DAYS = 30
_GENESIS_HASH = "0" * 64


def _utc_now() -> datetime:
    return datetime.now(UTC)


def hash_share_token(token: str) -> str:
    """Compute SHA-256 hex digest of a plaintext share token (plaintext is never stored)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def _resolve_active_link(
    repo: ShareLinkRepository,
    *,
    token: str,
    now: datetime,
) -> ShareLinkRecord:
    cleaned = token.strip()
    if not cleaned:
        raise NotFoundError("Audit link not found or expired.", code="SHARE_LINK_INVALID")
    link = await repo.get_by_token_hash(hash_share_token(cleaned))
    if link is None or link.revoked_at is not None or link.expires_at <= now:
        raise NotFoundError("Audit link not found or expired.", code="SHARE_LINK_INVALID")
    return link


@dataclass(frozen=True, slots=True)
class CreatedShareLink:
    """One-time response carrying the plaintext token returned only upon creation."""

    link: ShareLinkRecord
    token: str
    audit_path: str


@dataclass(frozen=True, slots=True)
class AuditOverviewResult:
    """Public read-only audit overview for an active auditor share link (UC-05)."""

    company_name: str
    epr_year: int
    ledger_ok: bool
    latest_seq: int
    latest_hash: str
    categories: list[CategoryProgressMetrics]
    batches: list[DropoffSummaryView]
    generated_at: datetime


class ListShareLinks:
    """List active and revoked auditor share links for the caller's company."""

    def __init__(self, *, share_link_repo: ShareLinkRepository) -> None:
        self._repo = share_link_repo

    async def execute(
        self,
        principal: Principal,
        *,
        company_id: UUID | None = None,
    ) -> list[ShareLinkRecord]:
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        return await self._repo.list_by_company(resolved_company_id)


class CreateShareLink:
    """Create a time-limited (<= 30 days) hashed auditor share link (FR-LED-06)."""

    def __init__(
        self,
        *,
        share_link_repo: ShareLinkRepository,
        brand_query_repo: BrandQueryRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._share_link_repo = share_link_repo
        self._brand_query_repo = brand_query_repo
        self._clock = clock

    async def execute(
        self,
        principal: Principal,
        *,
        expires_in_days: int = 14,
        company_id: UUID | None = None,
    ) -> CreatedShareLink:
        if expires_in_days < 1 or expires_in_days > MAX_SHARE_LINK_DAYS:
            raise ValidationError(
                f"expires_in_days must be between 1 and {MAX_SHARE_LINK_DAYS}.",
                code="INVALID_EXPIRY",
            )
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        if await self._brand_query_repo.get_company_name(resolved_company_id) is None:
            raise NotFoundError("Company not found.")

        now = self._clock()
        token = secrets.token_urlsafe(32)
        link = ShareLinkRecord(
            id=uuid4(),
            company_id=resolved_company_id,
            token_hash=hash_share_token(token),
            created_by=principal.user_id,
            expires_at=now + timedelta(days=expires_in_days),
            created_at=now,
            revoked_at=None,
        )
        saved = await self._share_link_repo.create(link)
        return CreatedShareLink(link=saved, token=token, audit_path=f"/verify/{token}")


class RevokeShareLink:
    """Revoke an auditor share link immediately; cross-tenant link IDs return 404 (AT-11)."""

    def __init__(
        self,
        *,
        share_link_repo: ShareLinkRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._repo = share_link_repo
        self._clock = clock

    async def execute(
        self,
        principal: Principal,
        *,
        link_id: UUID,
        company_id: UUID | None = None,
    ) -> None:
        resolved_company_id = resolve_brand_company_id(principal, company_id)
        existing = await self._repo.get_by_id(link_id)
        if existing is None or existing.company_id != resolved_company_id:
            raise NotFoundError("Share link not found.")
        if existing.revoked_at is None:
            await self._repo.revoke(link_id, revoked_at=self._clock())


class GetAuditOverview:
    """Public read-only auditor view of EPR progress, ledger head, and verified batches."""

    def __init__(
        self,
        *,
        share_link_repo: ShareLinkRepository,
        brand_query_repo: BrandQueryRepository,
        uow_factory: Callable[[], UnitOfWork],
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._share_link_repo = share_link_repo
        self._brand_query_repo = brand_query_repo
        self._uow_factory = uow_factory
        self._clock = clock
        self._progress_uc = GetBrandProgress(brand_query_repo=brand_query_repo, clock=clock)

    async def execute(self, *, token: str, year: int = 1) -> AuditOverviewResult:
        now = self._clock()
        link = await _resolve_active_link(self._share_link_repo, token=token, now=now)
        progress = await self._progress_uc.execute_for_company(link.company_id, year=year)
        batches = await self._brand_query_repo.list_verified_batches(link.company_id, limit=50)
        async with self._uow_factory() as uow:
            verification = await uow.ledger.verify()
        return AuditOverviewResult(
            company_name=progress.company_name,
            epr_year=progress.epr_year,
            ledger_ok=verification.ok,
            latest_seq=verification.latest_seq or 0,
            latest_hash=verification.latest_hash or _GENESIS_HASH,
            categories=progress.categories,
            batches=batches,
            generated_at=now,
        )


class GetAuditDropoffDetail:
    """Public read-only batch evidence view scoped strictly to the share link's verified batches."""

    def __init__(
        self,
        *,
        share_link_repo: ShareLinkRepository,
        brand_query_repo: BrandQueryRepository,
        dropoff_query_repo: DropoffQueryRepository,
        storage: ObjectStorage,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._share_link_repo = share_link_repo
        self._brand_query_repo = brand_query_repo
        self._dropoff_query_repo = dropoff_query_repo
        self._storage = storage
        self._clock = clock

    async def execute(self, *, token: str, dropoff_id: UUID) -> DropoffDetailWithUrls:
        link = await _resolve_active_link(
            self._share_link_repo,
            token=token,
            now=self._clock(),
        )
        allowed = await self._brand_query_repo.is_verified_dropoff_for_company(
            link.company_id,
            dropoff_id,
        )
        if not allowed:
            raise NotFoundError("Drop-off not found.")

        detail = await self._dropoff_query_repo.get_detail(dropoff_id)
        if detail is None:
            raise NotFoundError("Drop-off not found.")

        presigned = [
            PresignedImageView(
                kind=img.kind,
                attempt=img.attempt,
                url=await self._storage.presign_get(img.storage_key, ttl_s=PRESIGN_TTL_S),
                sha256=img.sha256,
            )
            for img in detail.images
        ]
        return DropoffDetailWithUrls(detail=detail, images=presigned)
