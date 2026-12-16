"""Hash-chained ledger browse (admin) and public verification endpoints (BE-06, FR-LED)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from phero.application.ports.auth import Principal
from phero.container import Container
from phero.domain.values import UserRole
from phero.presentation.deps import get_container, require_roles
from phero.presentation.schemas.common import PROBLEM_RESPONSES, LedgerEventType
from phero.presentation.schemas.ledger import (
    LedgerEntryResponse,
    LedgerListResponse,
    LedgerVerifyResponse,
)

router = APIRouter(prefix="/ledger", tags=["ledger"])


@router.get("", response_model=LedgerListResponse, responses=PROBLEM_RESPONSES)
async def list_ledger_entries(
    _principal: Annotated[Principal, Depends(require_roles(UserRole.ADMIN))],
    container: Annotated[Container, Depends(get_container)],
    from_seq: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> LedgerListResponse:
    """Browse append-only ledger entries ordered by seq ascending (admin only)."""
    page = await container.list_ledger_entries_use_case().execute(
        from_seq=from_seq,
        limit=limit,
    )
    items = [
        LedgerEntryResponse(
            seq=entry.seq,
            event_type=LedgerEventType(entry.event_type.value),
            entity_type=entry.entity_type,
            entity_id=entry.entity_id,
            payload=entry.payload,
            payload_sha256=entry.payload_sha256,
            image_sha256=list(entry.image_sha256),
            prev_hash=entry.prev_hash,
            hash=entry.hash,
            created_at=entry.created_at,
        )
        for entry in page.items
    ]
    return LedgerListResponse(items=items, next_cursor=page.next_cursor)


@router.get("/verify", response_model=LedgerVerifyResponse, responses=PROBLEM_RESPONSES)
async def verify_ledger(
    container: Annotated[Container, Depends(get_container)],
    from_seq: Annotated[int, Query(alias="from", ge=1)] = 1,
    to_seq: Annotated[int | None, Query(alias="to", ge=1)] = None,
) -> LedgerVerifyResponse:
    """Publicly verify hash-chain integrity over an inclusive sequence range (FR-LED-04)."""
    result = await container.verify_ledger_use_case().execute(
        from_seq=from_seq,
        to_seq=to_seq,
    )
    return LedgerVerifyResponse(
        ok=result.ok,
        checked=result.checked,
        first_broken_seq=result.first_broken_seq,
        latest_seq=result.latest_seq,
        latest_hash=result.latest_hash,
    )
