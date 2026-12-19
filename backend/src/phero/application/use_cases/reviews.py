"""Human-in-the-loop review and shop photo retake use cases (BE-08, FR-DEC-03/04, FR-DROP-07)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from phero.application.ports.auth import Principal
from phero.application.ports.dropoff_queries import DropoffQueryRepository
from phero.application.ports.dropoffs import DropoffImageRecord, DropoffRecord, ReviewRecord
from phero.application.ports.pipeline import ImageSanitizer
from phero.application.ports.storage import ObjectStorage
from phero.application.ports.uow import UnitOfWork
from phero.application.use_cases.dropoff_reads import (
    PRESIGN_TTL_S,
    DropoffDetailWithUrls,
    PresignedImageView,
)
from phero.application.use_cases.dropoffs import MAX_IMAGE_BYTES
from phero.domain.errors import ConflictError, NotFoundError, ValidationError
from phero.domain.services.integrity import with_zone
from phero.domain.values import DropoffStatus


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class HeldReviewsPage:
    items: list[DropoffDetailWithUrls]
    next_cursor: str | None


@dataclass(frozen=True, slots=True)
class ReviewOutcome:
    dropoff: DropoffRecord
    resume_payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class RetakeOutcome:
    dropoff: DropoffRecord
    resume_payload: dict[str, Any]


class ListHeldReviews:
    """List held drop-offs with full evidence and <=15-min presigned photo URLs (FR-DEC-03)."""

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
        limit: int = 20,
        cursor: str | None = None,
    ) -> HeldReviewsPage:
        offset = 0
        if cursor is not None:
            try:
                offset = int(cursor)
            except ValueError as exc:
                raise ValidationError("Invalid pagination cursor.", code="INVALID_CURSOR") from exc
            if offset < 0:
                raise ValidationError("Invalid pagination cursor.", code="INVALID_CURSOR")

        details, has_more = await self._query_repo.list_held_details(limit=limit, offset=offset)
        hydrated: list[DropoffDetailWithUrls] = []
        for detail in details:
            urls = [
                PresignedImageView(
                    kind=img.kind,
                    attempt=img.attempt,
                    url=await self._storage.presign_get(img.storage_key, ttl_s=PRESIGN_TTL_S),
                    sha256=img.sha256,
                )
                for img in detail.images
            ]
            hydrated.append(DropoffDetailWithUrls(detail=detail, images=urls))

        next_cursor = str(offset + limit) if has_more else None
        return HeldReviewsPage(items=hydrated, next_cursor=next_cursor)


class ReviewDropoff:
    """Record an admin approve/reject decision on a held drop-off and prepare graph resume."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def execute(
        self,
        *,
        dropoff_id: UUID,
        reviewer_id: UUID,
        decision: str,
        note: str,
    ) -> ReviewOutcome:
        if decision not in ("approve", "reject"):
            raise ValidationError(
                "Decision must be 'approve' or 'reject'.",
                code="INVALID_DECISION",
            )
        clean_note = note.strip()
        if not clean_note:
            raise ValidationError("A review note is required.", code="NOTE_REQUIRED")

        now = self._clock()
        new_status = DropoffStatus.APPROVED if decision == "approve" else DropoffStatus.REJECTED

        async with self._uow_factory() as uow:
            dropoff = await uow.dropoffs.get(dropoff_id)
            if dropoff is None:
                raise NotFoundError("Drop-off not found.")
            if dropoff.status != DropoffStatus.HELD:
                raise ConflictError(
                    f"Drop-off {dropoff.code} is '{dropoff.status.value}', not 'held'.",
                    code="DROPOFF_NOT_HELD",
                    title="Drop-off not held",
                )

            review = ReviewRecord(
                id=uuid4(),
                dropoff_id=dropoff.id,
                reviewer_id=reviewer_id,
                decision=decision,
                note=clean_note,
                decided_at=now,
            )
            await uow.dropoffs.save_review(review)
            updated = await uow.dropoffs.update_decision(
                dropoff.id,
                status=new_status,
                reasons=dropoff.reasons,
                decided_at=now,
            )
            await uow.commit()

        # Matches buildplan §4.3 exact resume payload for LangGraph human_review interrupt.
        resume_payload: dict[str, Any] = {
            "decision": decision,
            "reviewer_id": str(reviewer_id),
            "note": clean_note,
        }
        return ReviewOutcome(dropoff=updated, resume_payload=resume_payload)


class SubmitRetake:
    """Accept a replacement mat photo for a retake_requested drop-off and prepare graph resume."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        storage: ObjectStorage,
        image_sanitizer: ImageSanitizer,
        max_retakes: int = 2,
    ) -> None:
        self._uow_factory = uow_factory
        self._storage = storage
        self._image_sanitizer = image_sanitizer
        self._max_retakes = max_retakes

    async def execute(
        self,
        *,
        principal: Principal,
        dropoff_id: UUID,
        mat_photo_bytes: bytes,
        exif_taken_at: datetime | None = None,
    ) -> RetakeOutcome:
        async with self._uow_factory() as uow:
            dropoff = await uow.dropoffs.get(dropoff_id)
        if dropoff is None:
            raise NotFoundError("Drop-off not found.")
        principal.assert_shop_access(dropoff.shop_id)

        if dropoff.status != DropoffStatus.RETAKE_REQUESTED:
            raise ConflictError(
                f"Drop-off {dropoff.code} is not awaiting a retake "
                f"(current status: {dropoff.status.value}).",
                code="RETAKE_NOT_REQUESTED",
                title="Retake not requested",
            )
        if dropoff.retakes >= self._max_retakes:
            raise ConflictError(
                f"Drop-off {dropoff.code} has already used all {self._max_retakes} retakes.",
                code="RETAKES_EXHAUSTED",
                title="Retakes exhausted",
            )

        exif_taken_at = with_zone(exif_taken_at)
        sanitized = self._image_sanitizer.sanitize(mat_photo_bytes, max_bytes=MAX_IMAGE_BYTES)
        attempt = dropoff.retakes + 1
        mat_key = f"dropoffs/{dropoff.id}/mat_{attempt}.jpg"
        await self._storage.put(mat_key, sanitized.data, sanitized.content_type)

        image = DropoffImageRecord(
            id=uuid4(),
            dropoff_id=dropoff.id,
            kind="mat",
            attempt=attempt,
            storage_key=mat_key,
            sha256=sanitized.sha256,
            width=sanitized.width,
            height=sanitized.height,
        )

        async with self._uow_factory() as uow:
            updated = await uow.dropoffs.record_retake(
                dropoff.id,
                image=image,
                exif_taken_at=exif_taken_at,
            )
            await uow.commit()

        resume_payload: dict[str, Any] = {
            "kind": "retake",
            "attempt": attempt,
            "mat_image": {
                "storage_key": mat_key,
                "sha256": sanitized.sha256,
            },
            "exif_taken_at": exif_taken_at.isoformat() if exif_taken_at is not None else None,
        }
        return RetakeOutcome(dropoff=updated, resume_payload=resume_payload)
