"""Hash-chained ledger browse and verification schemas (FR-LED)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from phero.presentation.schemas.common import LedgerEventType


class LedgerEntryResponse(BaseModel):
    seq: int = Field(ge=1)
    event_type: LedgerEventType
    entity_type: str = Field(examples=["dropoff"])
    entity_id: UUID
    payload: dict[str, Any] = Field(
        description="Canonical PII-free payload (codes and masked MSISDN only)."
    )
    payload_sha256: str
    image_sha256: list[str]
    prev_hash: str
    hash: str
    created_at: datetime


class LedgerListResponse(BaseModel):
    items: list[LedgerEntryResponse]
    next_cursor: str | None = None


class LedgerVerifyResponse(BaseModel):
    ok: bool
    checked: int = Field(ge=0)
    first_broken_seq: int | None = None
    latest_seq: int | None = None
    latest_hash: str | None = None
