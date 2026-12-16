"""PostgreSQL integration tests for UoW, append-only ledger trigger, outbox, and seed.

Run with a migrated Postgres 16 + pgvector database by setting PHERO_TEST_DATABASE_URL, e.g.:
    $env:PHERO_TEST_DATABASE_URL="postgresql+asyncpg://phero:phero@localhost:5432/phero_test"
"""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from phero.application.ports.dropoffs import DropoffRecord
from phero.domain.model.ledger import LedgerEvent
from phero.domain.values import DropoffStatus, Kg, LedgerEventType, OutboxTopic, RewardType
from phero.infrastructure.db.seed import seed_database
from phero.infrastructure.db.session import create_engine, create_session_factory
from phero.infrastructure.db.uow import SqlAlchemyUnitOfWork

TEST_DB_URL = os.environ.get("PHERO_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(
    not TEST_DB_URL,
    reason="Set PHERO_TEST_DATABASE_URL to run live PostgreSQL integration tests",
)


async def test_postgres_seed_uow_ledger_trigger_concurrency_and_outbox() -> None:
    engine = create_engine(TEST_DB_URL)
    session_factory = create_session_factory(engine)
    try:
        # 1. Seed twice to verify idempotency.
        async with session_factory() as session:
            plan = await seed_database(session, historical_dropoffs=25)
        async with session_factory() as session:
            await seed_database(session, historical_dropoffs=25)

        shop_id = plan.shops[0]["id"]
        collector_id = plan.collectors[0]["id"]

        # 2. Verify UoW atomic commit + rollback.
        uow = SqlAlchemyUnitOfWork(session_factory)
        rolled_back_id = uuid4()
        with pytest.raises(RuntimeError, match="force-rollback"):
            async with uow:
                await uow.dropoffs.add(
                    DropoffRecord(
                        id=rolled_back_id,
                        code=f"D-RB-{rolled_back_id.hex[:6]}",
                        shop_id=shop_id,
                        collector_id=collector_id,
                        typed_kg=Kg(Decimal("1.500")),
                        all_items_on_mat=True,
                        reward=RewardType.BKASH,
                        status=DropoffStatus.RECEIVED,
                        idempotency_key=f"rb:{rolled_back_id}",
                        received_at=datetime.now(UTC),
                    )
                )
                raise RuntimeError("force-rollback")

        async with uow:
            assert await uow.dropoffs.get(rolled_back_id) is None

        # 3. Verify two concurrent ledger appends keep the chain valid (advisory lock).
        async def _append_event(tag: str) -> int:
            local_uow = SqlAlchemyUnitOfWork(session_factory)
            async with local_uow:
                entry = await local_uow.ledger.append(
                    LedgerEvent(
                        event_type=LedgerEventType.DROPOFF_ACCEPTED,
                        entity_type="dropoff",
                        entity_id=uuid4(),
                        payload={"tag": tag, "typed_kg": "2.000"},
                    )
                )
                await local_uow.commit()
                return entry.seq

        seq_a, seq_b = await asyncio.gather(_append_event("c1"), _append_event("c2"))
        assert seq_a != seq_b

        async with uow:
            verify_res = await uow.ledger.verify()
            assert verify_res.ok is True
            recorded_id = (await uow.ledger.list_entries(from_seq=seq_a, limit=1))[0].entity_id
            assert await uow.ledger.has_event(recorded_id, LedgerEventType.DROPOFF_ACCEPTED)
            assert not await uow.ledger.has_event(recorded_id, LedgerEventType.PAYOUT_SENT)
            assert not await uow.ledger.has_event(uuid4(), LedgerEventType.DROPOFF_ACCEPTED)

        # 4. Verify append-only trigger blocks UPDATE and DELETE on ledger_entries.
        async with session_factory() as session:
            with pytest.raises(DBAPIError, match="append-only"):
                await session.execute(
                    text("UPDATE ledger_entries SET payload = '{}'::jsonb WHERE seq = :seq"),
                    {"seq": seq_a},
                )
            await session.rollback()

            with pytest.raises(DBAPIError, match="append-only"):
                await session.execute(
                    text("DELETE FROM ledger_entries WHERE seq = :seq"),
                    {"seq": seq_a},
                )
            await session.rollback()

        # 5. Verify outbox enqueue + claim_batch + mark_done.
        async with uow:
            msg = await uow.outbox.enqueue(OutboxTopic.SMS_SEND, {"dropoff_code": "D-TEST"})
            await uow.commit()

        async with uow:
            claimed = await uow.outbox.claim_batch(limit=10)
            assert any(item.id == msg.id for item in claimed)
            await uow.outbox.mark_done(msg.id)
            await uow.commit()
    finally:
        await engine.dispose()
