"""Immutable domain models for the tamper-evident hash-chained ledger (FR-LED)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from phero.domain.values import LedgerEventType

# Keys that must never appear in ledger payloads (FR-LED-05: no PII in ledger).
_FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {
        "phone",
        "full_name",
        "collector_name",
        "owner_name",
        "msisdn",
        "payout_msisdn",
        "nid",
        "email",
        "password",
    }
)


def _assert_no_pii_keys(data: Any) -> None:
    if isinstance(data, Mapping):
        for key, value in data.items():
            if str(key).lower() in _FORBIDDEN_PII_KEYS:
                raise ValueError(f"Ledger payload must not contain PII key: {key!r}")
            _assert_no_pii_keys(value)
    elif isinstance(data, (list, tuple)):
        for item in data:
            _assert_no_pii_keys(item)


@dataclass(frozen=True, slots=True)
class LedgerEvent:
    """Input event appended to the hash-chained ledger inside a business Unit of Work."""

    event_type: LedgerEventType
    entity_type: str
    entity_id: UUID
    payload: dict[str, Any]
    image_sha256: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.entity_type.strip():
            raise ValueError("entity_type must be non-empty")
        _assert_no_pii_keys(self.payload)


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    """Immutable persisted ledger row."""

    seq: int
    event_type: LedgerEventType
    entity_type: str
    entity_id: UUID
    payload: dict[str, Any]
    payload_sha256: str
    image_sha256: tuple[str, ...]
    prev_hash: str
    hash: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class VerifyResult:
    """Outcome of verifying a contiguous range of ledger entries."""

    ok: bool
    checked: int
    first_broken_seq: int | None
    latest_seq: int | None
    latest_hash: str | None
