"""Contract tests for in-memory port fakes (Payout, SMS, Storage, Ledger, UoW)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from phero.application.ports.dropoffs import DropoffRecord
from phero.application.ports.payout import PayoutProvider, PayoutRequest
from phero.application.ports.sms import SmsMessage, SmsSender
from phero.application.ports.storage import ObjectStorage
from phero.application.ports.uow import UnitOfWork
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.model.ledger import LedgerEvent
from phero.domain.values import (
    DropoffStatus,
    Kg,
    LedgerEventType,
    OutboxTopic,
    PayoutStatus,
    Phone,
    RewardType,
    Taka,
)
from tests.fakes.payout import FakePayoutProvider
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork


async def test_fake_payout_provider_idempotency_and_retries() -> None:
    provider: PayoutProvider = FakePayoutProvider(fail_next_n=2)
    req = PayoutRequest(
        dropoff_id=uuid4(),
        idempotency_key="payout:D-1043",
        amount_bdt=Taka(Decimal("34")),
        msisdn=Phone("01712-344521"),
        reward=RewardType.BKASH,
    )

    first = await provider.pay(req)
    second = await provider.pay(req)
    third = await provider.pay(req)
    retry_after_success = await provider.pay(req)

    assert first.status == PayoutStatus.FAILED
    assert second.status == PayoutStatus.FAILED
    assert third.status == PayoutStatus.SENT
    assert third.provider_ref is not None
    assert retry_after_success == third
    assert isinstance(provider, FakePayoutProvider)
    assert provider.paid_count == 1


async def test_fake_sms_sender_deduplicates_by_idempotency_key() -> None:
    sender: SmsSender = FakeSmsSender()
    msg = SmsMessage(
        to=Phone("01712344521"),
        body="ফেরো: ২.৮ কেজি প্লাস্টিক জমা হয়েছে। ৩৪ টাকা পাঠানো হয়েছে।",
        idempotency_key="sms:payout:D-1043",
    )

    r1 = await sender.send(msg)
    r2 = await sender.send(msg)

    assert r1.sent is True
    assert r2 == r1
    assert isinstance(sender, FakeSmsSender)
    assert len(sender.sent_messages) == 1


async def test_fake_object_storage_roundtrip_and_ttl_limit() -> None:
    storage: ObjectStorage = FakeObjectStorage()
    await storage.put("dropoffs/1/mat.jpg", b"jpeg-bytes", "image/jpeg")

    assert await storage.get("dropoffs/1/mat.jpg") == b"jpeg-bytes"
    url = await storage.presign_get("dropoffs/1/mat.jpg", ttl_s=900)
    assert "dropoffs/1/mat.jpg" in url

    with pytest.raises(ValueError, match="900"):
        await storage.presign_get("dropoffs/1/mat.jpg", ttl_s=901)

    with pytest.raises(NotFoundError):
        await storage.get("dropoffs/missing.jpg")


async def test_fake_uow_commits_atomically_and_rolls_back_on_error() -> None:
    fake_uow = FakeUnitOfWork()
    uow: UnitOfWork = fake_uow
    shop_id = uuid4()
    collector_id = uuid4()
    dropoff_id = uuid4()
    now = datetime.now(UTC)

    record = DropoffRecord(
        id=dropoff_id,
        code="D-1043",
        shop_id=shop_id,
        collector_id=collector_id,
        typed_kg=Kg(Decimal("2.800")),
        all_items_on_mat=False,
        reward=RewardType.BKASH,
        status=DropoffStatus.APPROVED,
        idempotency_key="idem-001",
        received_at=now,
    )
    event = LedgerEvent(
        event_type=LedgerEventType.DROPOFF_ACCEPTED,
        entity_type="dropoff",
        entity_id=dropoff_id,
        payload={"dropoff_code": "D-1043", "typed_kg": "2.800"},
    )

    # Uncommitted transaction (exception raised) rolls back dropoff, ledger, and outbox.
    with pytest.raises(RuntimeError, match="boom"):
        async with uow:
            await uow.dropoffs.add(record)
            await uow.ledger.append(event)
            await uow.outbox.enqueue(OutboxTopic.SMS_SEND, {"dropoff_code": "D-1043"})
            raise RuntimeError("boom")

    assert await fake_uow.dropoffs.get(dropoff_id) is None
    assert await fake_uow.ledger.list_entries() == []
    assert await fake_uow.outbox.claim_batch() == []

    # Committed transaction persists all three and keeps the ledger hash chain valid.
    async with uow:
        await uow.dropoffs.add(record)
        entry = await uow.ledger.append(event)
        await uow.outbox.enqueue(OutboxTopic.SMS_SEND, {"dropoff_code": "D-1043"})
        await uow.commit()

    assert entry.seq == 1
    assert await fake_uow.dropoffs.get(dropoff_id) == record
    assert (await fake_uow.ledger.verify()).ok is True
    claimed = await fake_uow.outbox.claim_batch()
    assert len(claimed) == 1

    # Duplicate idempotency key for the same shop raises ConflictError.
    with pytest.raises(ConflictError):
        await fake_uow.dropoffs.add(record)

    # Tampering with the committed ledger row is detected at seq=1.
    fake_uow.ledger.tamper_payload(1, {"dropoff_code": "D-1043", "typed_kg": "99.000"})
    tampered_check = await fake_uow.ledger.verify()
    assert tampered_check.ok is False
    assert tampered_check.first_broken_seq == 1
