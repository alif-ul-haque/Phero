"""Unit tests for domain value objects and canonical SHA-256 ledger hashing."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest

from phero.domain.model.ledger import LedgerEntry, LedgerEvent
from phero.domain.services.ledger_chain import (
    GENESIS_PREV_HASH,
    canonical_json,
    compute_entry_hash,
    compute_payload_sha256,
    verify_chain,
)
from phero.domain.values import GeoPoint, LedgerEventType, Phone, Sha256
from tests.fakes.ledger import FakeLedgerRepository


def test_phone_normalizes_bd_formats_and_masks_middle_digits() -> None:
    p1 = Phone("01712-344521")
    p2 = Phone("01712344521")
    p3 = Phone("+880 1712 344521")
    assert p1 == p2 == p3
    assert str(p1) == "+8801712344521"
    assert p1.local == "01712344521"
    assert p1.masked == "01712-••4521"

    with pytest.raises(ValueError):
        Phone("12345")


def test_geopoint_and_sha256_validate_bounds() -> None:
    pt = GeoPoint(lat=23.8069, lng=90.3687)
    assert pt.lat == 23.8069

    with pytest.raises(ValueError):
        GeoPoint(lat=95.0, lng=90.0)

    digest = Sha256("A" * 64)
    assert str(digest) == "a" * 64

    with pytest.raises(ValueError):
        Sha256("not-a-sha256")


def test_ledger_event_rejects_pii_keys() -> None:
    entity_id = UUID("7d0c5c1e-0000-4000-8000-000000001043")
    with pytest.raises(ValueError, match="PII"):
        LedgerEvent(
            event_type=LedgerEventType.DROPOFF_ACCEPTED,
            entity_type="dropoff",
            entity_id=entity_id,
            payload={"dropoff_code": "D-1043", "phone": "01712344521"},
        )


def test_ledger_chain_golden_vector_and_float_rejection() -> None:
    payload = {
        "typed_kg": Decimal("2.800"),
        "dropoff_code": "D-1043",
        "decided_at": datetime(2026, 12, 14, 5, 46, 10, tzinfo=UTC),
    }
    expected_canonical = (
        '{"decided_at":"2026-12-14T05:46:10Z","dropoff_code":"D-1043","typed_kg":"2.800"}'
    )
    assert canonical_json(payload) == expected_canonical

    img_a = "a" * 64
    img_b = "b" * 64
    preimage = f"{GENESIS_PREV_HASH}|DROPOFF_ACCEPTED|{expected_canonical}|{img_a},{img_b}"
    expected_hash = hashlib.sha256(preimage.encode("utf-8")).hexdigest()

    # Order of image_sha256 input must not affect the hash (sorted before joining).
    actual_hash = compute_entry_hash(
        prev_hash=GENESIS_PREV_HASH,
        event_type=LedgerEventType.DROPOFF_ACCEPTED,
        payload=payload,
        image_sha256=(img_b, img_a),
    )
    assert actual_hash == expected_hash

    with pytest.raises(TypeError, match="float"):
        canonical_json({"typed_kg": 2.8})


def test_verify_chain_detects_tampered_entry_at_exact_seq() -> None:
    now = datetime(2026, 12, 14, 5, 46, 10, tzinfo=UTC)
    entity_id = UUID("7d0c5c1e-0000-4000-8000-000000001043")
    p1 = {"dropoff_code": "D-1043", "typed_kg": "2.800"}
    h1 = compute_entry_hash(
        prev_hash=GENESIS_PREV_HASH,
        event_type=LedgerEventType.DROPOFF_ACCEPTED,
        payload=p1,
    )
    e1 = LedgerEntry(
        seq=1,
        event_type=LedgerEventType.DROPOFF_ACCEPTED,
        entity_type="dropoff",
        entity_id=entity_id,
        payload=p1,
        payload_sha256=compute_payload_sha256(p1),
        image_sha256=(),
        prev_hash=GENESIS_PREV_HASH,
        hash=h1,
        created_at=now,
    )

    p2 = {"dropoff_code": "D-1043", "amount_bdt": "34.00"}
    h2 = compute_entry_hash(
        prev_hash=h1,
        event_type=LedgerEventType.PAYOUT_SENT,
        payload=p2,
    )
    e2 = LedgerEntry(
        seq=2,
        event_type=LedgerEventType.PAYOUT_SENT,
        entity_type="dropoff",
        entity_id=entity_id,
        payload=p2,
        payload_sha256=compute_payload_sha256(p2),
        image_sha256=(),
        prev_hash=h1,
        hash=h2,
        created_at=now,
    )

    ok_res = verify_chain([e1, e2])
    assert ok_res.ok is True
    assert ok_res.checked == 2
    assert ok_res.first_broken_seq is None

    tampered_e2 = LedgerEntry(
        seq=e2.seq,
        event_type=e2.event_type,
        entity_type=e2.entity_type,
        entity_id=e2.entity_id,
        payload={"dropoff_code": "D-1043", "amount_bdt": "999.00"},
        payload_sha256=e2.payload_sha256,
        image_sha256=e2.image_sha256,
        prev_hash=e2.prev_hash,
        hash=e2.hash,
        created_at=e2.created_at,
    )
    broken_res = verify_chain([e1, tampered_e2])
    assert broken_res.ok is False
    assert broken_res.first_broken_seq == 2


async def test_an_entry_cannot_be_moved_to_another_dropoff_or_day() -> None:
    ledger = FakeLedgerRepository()
    entry = await ledger.append(
        LedgerEvent(LedgerEventType.PAYOUT_SENT, "dropoff", uuid4(), {"amount_bdt": "33.60"})
    )
    assert verify_chain([entry]).ok
    changes: tuple[dict[str, Any], ...] = (
        {"entity_id": uuid4()},
        {"entity_type": "pickup"},
        {"created_at": entry.created_at - timedelta(days=1)},
    )
    for change in changes:
        assert verify_chain([replace(entry, **change)]).first_broken_seq == 1
