"""Drop-off submission and SSE authorization use cases (BE-05, FR-DROP-03..06)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from phero.application.ports.auth import Principal
from phero.application.ports.dropoffs import DropoffImageRecord, DropoffRecord
from phero.application.ports.network import CollectorRepository, ShopRecord, ShopRepository
from phero.application.ports.pipeline import ImageSanitizer
from phero.application.ports.storage import ObjectStorage
from phero.application.ports.uow import UnitOfWork
from phero.application.use_cases.network import ensure_shop_approved
from phero.domain.errors import NotFoundError, ValidationError
from phero.domain.services.integrity import with_zone
from phero.domain.values import DropoffStatus, Kg, Phone, RewardType

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MIN_TYPED_KG = Decimal("0.05")
MAX_TYPED_KG = Decimal("50")


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class SubmitDropoffInput:
    """Validated input from POST /api/v1/dropoffs multipart upload."""

    mat_photo_bytes: bytes
    scale_photo_bytes: bytes
    collector_phone: str
    typed_kg: Decimal
    reward: RewardType
    idempotency_key: str
    all_items_on_mat: bool = False
    gps_lat: float | None = None
    gps_lng: float | None = None
    captured_at: datetime | None = None
    exif_taken_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class SubmitDropoffResult:
    """Outcome of SubmitDropoff indicating whether the background pipeline should be started."""

    dropoff: DropoffRecord
    should_start_pipeline: bool


class SubmitDropoff:
    """Validate, sanitize, store photos, persist drop-off idempotently (FR-DROP-03..05)."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        shop_repo: ShopRepository,
        collector_repo: CollectorRepository,
        storage: ObjectStorage,
        image_sanitizer: ImageSanitizer,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._uow_factory = uow_factory
        self._shop_repo = shop_repo
        self._collector_repo = collector_repo
        self._storage = storage
        self._image_sanitizer = image_sanitizer
        self._clock = clock

    async def execute(
        self,
        *,
        principal: Principal,
        data: SubmitDropoffInput,
    ) -> SubmitDropoffResult:
        shop: ShopRecord | None = None
        if principal.shop_id is not None:
            shop = await self._shop_repo.get(principal.shop_id)
        if shop is None:
            shop = await self._shop_repo.get_by_owner(principal.user_id)
        if shop is None:
            raise NotFoundError("No shop is linked to this account.")
        ensure_shop_approved(shop)

        if data.typed_kg < MIN_TYPED_KG or data.typed_kg > MAX_TYPED_KG:
            raise ValidationError(
                "Typed weight must be between 0.05 kg and 50 kg.",
                code="INVALID_WEIGHT",
                title="Invalid weight",
            )

        # Idempotency check (FR-DROP-03, AT-07): return existing drop-off without side effects.
        async with self._uow_factory() as uow:
            existing = await uow.dropoffs.get_by_idempotency_key(shop.id, data.idempotency_key)
            if existing is not None:
                return SubmitDropoffResult(dropoff=existing, should_start_pipeline=False)

        try:
            phone = Phone(data.collector_phone)
        except ValueError as exc:
            raise ValidationError(
                "Invalid Bangladesh mobile phone number.",
                code="INVALID_PHONE",
                title="Invalid phone number",
            ) from exc

        collector = await self._collector_repo.find_by_phone(phone)
        if collector is None:
            raise NotFoundError(
                "Collector is not registered. Register the collector before submitting.",
                code="COLLECTOR_NOT_FOUND",
                title="Collector not found",
            )

        mat_img = self._image_sanitizer.sanitize(data.mat_photo_bytes, max_bytes=MAX_IMAGE_BYTES)
        scale_img = self._image_sanitizer.sanitize(
            data.scale_photo_bytes, max_bytes=MAX_IMAGE_BYTES
        )

        dropoff_id = uuid4()
        mat_key = f"dropoffs/{dropoff_id}/mat_0.jpg"
        scale_key = f"dropoffs/{dropoff_id}/scale_0.jpg"

        await self._storage.put(mat_key, mat_img.data, mat_img.content_type)
        await self._storage.put(scale_key, scale_img.data, scale_img.content_type)

        now = self._clock()
        async with self._uow_factory() as uow:
            code = await uow.dropoffs.next_code()
            # The same request may have arrived twice at once. Only one at a time gets here.
            existing = await uow.dropoffs.get_by_idempotency_key(shop.id, data.idempotency_key)
            if existing is not None:
                return SubmitDropoffResult(dropoff=existing, should_start_pipeline=False)
            record = DropoffRecord(
                id=dropoff_id,
                code=code,
                shop_id=shop.id,
                collector_id=collector.id,
                typed_kg=Kg(data.typed_kg),
                all_items_on_mat=data.all_items_on_mat,
                reward=data.reward,
                status=DropoffStatus.RECEIVED,
                idempotency_key=data.idempotency_key,
                received_at=now,
                gps_lat=data.gps_lat,
                gps_lng=data.gps_lng,
                exif_taken_at=with_zone(data.exif_taken_at),
                captured_at=with_zone(data.captured_at),
                agent_thread_id=str(dropoff_id),
            )
            saved = await uow.dropoffs.add(record)
            await uow.dropoffs.add_images(
                saved.id,
                [
                    DropoffImageRecord(
                        id=uuid4(),
                        dropoff_id=saved.id,
                        kind="mat",
                        attempt=0,
                        storage_key=mat_key,
                        sha256=mat_img.sha256,
                        width=mat_img.width,
                        height=mat_img.height,
                    ),
                    DropoffImageRecord(
                        id=uuid4(),
                        dropoff_id=saved.id,
                        kind="scale",
                        attempt=0,
                        storage_key=scale_key,
                        sha256=scale_img.sha256,
                        width=scale_img.width,
                        height=scale_img.height,
                    ),
                ],
            )
            await uow.commit()

        return SubmitDropoffResult(dropoff=saved, should_start_pipeline=True)


class AuthorizeDropoffAccess:
    """Load a drop-off and enforce tenant scope (another shop's drop-off returns 404)."""

    def __init__(self, *, uow_factory: Callable[[], UnitOfWork]) -> None:
        self._uow_factory = uow_factory

    async def execute(self, *, principal: Principal, dropoff_id: UUID) -> DropoffRecord:
        async with self._uow_factory() as uow:
            record = await uow.dropoffs.get(dropoff_id)
        if record is None:
            raise NotFoundError("Drop-off not found.")
        principal.assert_shop_access(record.shop_id)
        return record
