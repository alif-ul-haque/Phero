"""Drop-off read and admin overview use cases with presigned photo URLs (BE-07)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

from phero.application.ports.auth import Principal
from phero.application.ports.dropoff_queries import (
    AdminOverviewView,
    DropoffDetailView,
    DropoffQueryRepository,
    DropoffSummaryView,
)
from phero.application.ports.network import ShopRepository
from phero.application.ports.storage import ObjectStorage
from phero.domain.errors import NotFoundError, ValidationError
from phero.domain.values import DropoffStatus, UserRole

PRESIGN_TTL_S = 900
_DHAKA_TZ = timezone(timedelta(hours=6))


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class PresignedImageView:
    kind: str
    attempt: int
    url: str
    sha256: str


@dataclass(frozen=True, slots=True)
class DropoffDetailWithUrls:
    detail: DropoffDetailView
    images: list[PresignedImageView]


@dataclass(frozen=True, slots=True)
class DropoffSummaryPage:
    items: list[DropoffSummaryView]
    next_cursor: str | None


class GetDropoffDetail:
    """Return full drop-off evidence with <=15-min presigned URLs and shop isolation (BE-07)."""

    def __init__(
        self,
        *,
        query_repo: DropoffQueryRepository,
        storage: ObjectStorage,
    ) -> None:
        self._query_repo = query_repo
        self._storage = storage

    async def execute(
        self,
        *,
        principal: Principal,
        dropoff_id: UUID,
    ) -> DropoffDetailWithUrls:
        detail = await self._query_repo.get_detail(dropoff_id)
        if detail is None:
            raise NotFoundError("Drop-off not found.")
        principal.assert_shop_access(detail.shop_id)

        presigned: list[PresignedImageView] = []
        for img in detail.images:
            url = await self._storage.presign_get(img.storage_key, ttl_s=PRESIGN_TTL_S)
            presigned.append(
                PresignedImageView(
                    kind=img.kind,
                    attempt=img.attempt,
                    url=url,
                    sha256=img.sha256,
                )
            )
        return DropoffDetailWithUrls(detail=detail, images=presigned)


class ListDropoffs:
    """List drop-offs scoped to caller's shop (shopkeeper) or all shops (admin)."""

    def __init__(
        self,
        *,
        query_repo: DropoffQueryRepository,
        shop_repo: ShopRepository,
    ) -> None:
        self._query_repo = query_repo
        self._shop_repo = shop_repo

    async def execute(
        self,
        *,
        principal: Principal,
        status: DropoffStatus | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
        limit: int = 20,
        cursor: str | None = None,
    ) -> DropoffSummaryPage:
        offset = 0
        if cursor is not None:
            try:
                offset = int(cursor)
            except ValueError as exc:
                raise ValidationError("Invalid pagination cursor.", code="INVALID_CURSOR") from exc
            if offset < 0:
                raise ValidationError("Invalid pagination cursor.", code="INVALID_CURSOR")

        scoped_shop_id: UUID | None = None
        if principal.role == UserRole.SHOPKEEPER:
            scoped_shop_id = principal.shop_id
            if scoped_shop_id is None:
                shop = await self._shop_repo.get_by_owner(principal.user_id)
                if shop is None:
                    return DropoffSummaryPage(items=[], next_cursor=None)
                scoped_shop_id = shop.id

        items, has_more = await self._query_repo.list_summaries(
            shop_id=scoped_shop_id,
            status=status,
            from_dt=from_dt,
            to_dt=to_dt,
            limit=limit,
            offset=offset,
        )
        next_cursor = str(offset + limit) if has_more else None
        return DropoffSummaryPage(items=items, next_cursor=next_cursor)


class GetAdminOverview:
    """Return live admin queue counts, today's verified kg (Asia/Dhaka), and latest ledger head."""

    def __init__(
        self,
        *,
        query_repo: DropoffQueryRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._query_repo = query_repo
        self._clock = clock

    async def execute(self) -> AdminOverviewView:
        now_dhaka = self._clock().astimezone(_DHAKA_TZ)
        dhaka_midnight = now_dhaka.replace(hour=0, minute=0, second=0, microsecond=0)
        today_start_utc = dhaka_midnight.astimezone(UTC)
        return await self._query_repo.get_admin_overview(today_start_utc=today_start_utc)
