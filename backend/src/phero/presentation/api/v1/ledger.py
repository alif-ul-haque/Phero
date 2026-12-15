"""Hash-chained ledger browse and public verification endpoints (OpenAPI v0 stubs)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from phero.presentation.api.v1._stubs import (
    STUB_DROPOFF_ID,
    STUB_HASH,
    STUB_IMAGE_SHA256,
    STUB_NOW,
    STUB_PREV_HASH,
)
from phero.presentation.deps import optional_bearer_token
from phero.presentation.schemas.common import PROBLEM_RESPONSES, LedgerEventType
from phero.presentation.schemas.ledger import (
    LedgerEntryResponse,
    LedgerListResponse,
    LedgerVerifyResponse,
)

router = APIRouter(prefix="/ledger", tags=["ledger"])


@router.get("", response_model=LedgerListResponse, responses=PROBLEM_RESPONSES)
async def list_ledger_entries(
    _token: Annotated[str | None, Depends(optional_bearer_token)],
    from_seq: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> LedgerListResponse:
    """Browse append-only ledger entries (admin)."""
    _ = (from_seq, limit)
    entry = LedgerEntryResponse(
        seq=24881,
        event_type=LedgerEventType.DROPOFF_ACCEPTED,
        entity_type="dropoff",
        entity_id=STUB_DROPOFF_ID,
        payload={
            "dropoff_code": "D-1043",
            "shop_code": "S-014",
            "collector_code": "P-0217",
            "msisdn_masked": "01712-••4521",
            "typed_kg": "2.800",
        },
        payload_sha256=STUB_IMAGE_SHA256,
        image_sha256=[STUB_IMAGE_SHA256],
        prev_hash=STUB_PREV_HASH,
        hash=STUB_HASH,
        created_at=STUB_NOW,
    )
    return LedgerListResponse(items=[entry], next_cursor=None)


@router.get("/verify", response_model=LedgerVerifyResponse, responses=PROBLEM_RESPONSES)
async def verify_ledger(
    from_seq: Annotated[int | None, Query(alias="from", ge=1)] = None,
    to_seq: Annotated[int | None, Query(alias="to", ge=1)] = None,
) -> LedgerVerifyResponse:
    """Publicly verify hash-chain integrity over a sequence range."""
    _ = (from_seq, to_seq)
    return LedgerVerifyResponse(
        ok=True,
        checked=1,
        first_broken_seq=None,
        latest_seq=24881,
        latest_hash=STUB_HASH,
    )
