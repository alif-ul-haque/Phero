"""Pure canonical JSON and SHA-256 hash-chain verification (buildplan §6.4, FR-LED-02)."""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from phero.domain.model.ledger import LedgerEntry, LedgerEvent, VerifyResult
from phero.domain.values import LedgerEventType

GENESIS_PREV_HASH: str = "0" * 64
RECORD_KEY = "record"


def _normalize_value(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        raise TypeError("Ledger payloads must not contain float; use Decimal or str")
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, datetime):
        utc_dt = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return utc_dt.isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(k): _normalize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize_value(item) for item in value]
    raise TypeError(f"Unsupported value type in ledger payload: {type(value).__name__}")


def canonical_json(payload: Mapping[str, Any]) -> str:
    """Serialize a ledger payload to canonical UTF-8 JSON (sorted keys, no whitespace)."""
    normalized = _normalize_value(payload)
    return json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_payload_sha256(payload: Mapping[str, Any]) -> str:
    """Return SHA-256 hex digest of the canonical JSON payload."""
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def compute_entry_hash(
    *,
    prev_hash: str,
    event_type: LedgerEventType,
    payload: Mapping[str, Any],
    image_sha256: Sequence[str] = (),
) -> str:
    """Compute sha256(prev_hash|event_type|canonical(payload)|sorted(image_sha256))."""
    canonical = canonical_json(payload)
    images_joined = ",".join(sorted(image_sha256))
    preimage = f"{prev_hash}|{event_type.value}|{canonical}|{images_joined}"
    return hashlib.sha256(preimage.encode("utf-8")).hexdigest()


def _record(entity_type: str, entity_id: UUID, at: datetime) -> dict[str, str]:
    return {"entity_type": entity_type, "entity_id": str(entity_id), "at": _normalize_value(at)}


def sealed_payload(event: LedgerEvent, at: datetime) -> dict[str, Any]:
    """The payload to store. It also says what the entry is about and when it was made.

    The hash covers the payload only. Without this, somebody with full access to the database
    could move an entry to another drop-off or another day, and nobody would notice (E7).
    """
    record = _record(event.entity_type, event.entity_id, at)
    return {**copy.deepcopy(event.payload), RECORD_KEY: record}


def _record_is_true(entry: LedgerEntry) -> bool:
    """Entries from before 19 Dec 2026 have no record. Nobody can remove one: the hash breaks."""
    record = entry.payload.get(RECORD_KEY)
    return record is None or record == _record(entry.entity_type, entry.entity_id, entry.created_at)


def verify_chain(
    entries: Sequence[LedgerEntry],
    *,
    expected_prev_hash: str = GENESIS_PREV_HASH,
) -> VerifyResult:
    """Verify a sequence of ledger entries ordered by seq ascending."""
    if not entries:
        return VerifyResult(
            ok=True,
            checked=0,
            first_broken_seq=None,
            latest_seq=None,
            latest_hash=None,
        )

    prev = expected_prev_hash
    prev_seq: int | None = None
    checked = 0

    for entry in entries:
        checked += 1
        if prev_seq is not None and entry.seq != prev_seq + 1:
            return VerifyResult(
                ok=False,
                checked=checked,
                first_broken_seq=entry.seq,
                latest_seq=entries[-1].seq,
                latest_hash=entries[-1].hash,
            )

        expected_payload_sha = compute_payload_sha256(entry.payload)
        expected_hash = compute_entry_hash(
            prev_hash=prev,
            event_type=entry.event_type,
            payload=entry.payload,
            image_sha256=entry.image_sha256,
        )
        if (
            entry.prev_hash != prev
            or entry.payload_sha256 != expected_payload_sha
            or entry.hash != expected_hash
            or not _record_is_true(entry)
        ):
            return VerifyResult(
                ok=False,
                checked=checked,
                first_broken_seq=entry.seq,
                latest_seq=entries[-1].seq,
                latest_hash=entries[-1].hash,
            )

        prev = entry.hash
        prev_seq = entry.seq

    return VerifyResult(
        ok=True,
        checked=checked,
        first_broken_seq=None,
        latest_seq=entries[-1].seq,
        latest_hash=entries[-1].hash,
    )
