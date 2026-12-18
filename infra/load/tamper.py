"""Is a changed ledger entry always found? (E7, AT-10)

    backend/.venv/Scripts/python infra/load/tamper.py --database-url postgresql+asyncpg://...

Use a throw-away database with the migrations applied. The script fills the ledger up to 1,000
entries. Then it changes one random entry 100 times, as somebody with full access to the database
could do, and asks the verifier of the app. Every change is undone by rolling back.
"""

import argparse
import asyncio
import json
import random
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text

from phero.domain.model.ledger import LedgerEvent
from phero.domain.values import LedgerEventType
from phero.infrastructure.db.repositories.ledger import SqlAlchemyLedgerRepository
from phero.infrastructure.db.session import create_engine, create_session_factory

REPO = Path(__file__).parents[2]
ENTRIES, EDITS, SEED = 1000, 100, 20261219

# One way to cheat per line: what is changed, and the new value.
CHANGES = {
    "payload": 'payload = payload || \'{"typed_kg": "99.000"}\'::jsonb',
    "entity": "entity_id = gen_random_uuid()",
    "event type": "event_type = CASE WHEN event_type = 'PAYOUT_SENT' "
    "THEN 'DROPOFF_BLOCKED'::ledger_event ELSE 'PAYOUT_SENT'::ledger_event END",
    "time": "created_at = created_at - interval '1 day'",
    "own hash": "hash = repeat('a', 64)",
    "previous hash": "prev_hash = repeat('b', 64)",
}


async def run(database_url: str) -> dict[str, object]:
    engine = create_engine(database_url)
    sessions = create_session_factory(engine)
    pick = random.Random(SEED)
    try:
        async with sessions() as session:
            ledger = SqlAlchemyLedgerRepository(session)
            last = await session.scalar(text("SELECT coalesce(max(seq), 0) FROM ledger_entries"))
            for number in range(last, ENTRIES):
                await ledger.append(
                    LedgerEvent(
                        event_type=LedgerEventType.DROPOFF_ACCEPTED,
                        entity_type="dropoff",
                        entity_id=uuid.UUID(int=pick.getrandbits(128), version=4),
                        payload={"typed_kg": f"{number % 15 + 1}.000", "shop_code": "S-TEST"},
                    )
                )
            await session.commit()
            start = time.perf_counter()
            clean = await ledger.verify()
            verify_s = time.perf_counter() - start
            total = clean.checked
        if not clean.ok:
            raise SystemExit(f"The ledger is already broken at {clean.first_broken_seq}")

        found = exact = 0
        missed: list[dict[str, object]] = []
        per_change = {name: [0, 0] for name in CHANGES}
        for number in range(EDITS):
            name = list(CHANGES)[number % len(CHANGES)]
            seq = pick.randint(1, total)
            async with sessions() as session:
                # A superuser can switch off the trigger that forbids changes.
                await session.execute(text("SET LOCAL session_replication_role = replica"))
                edited = await session.execute(
                    text(f"UPDATE ledger_entries SET {CHANGES[name]} WHERE seq = :seq"),
                    {"seq": seq},
                )
                assert edited.rowcount == 1
                result = await SqlAlchemyLedgerRepository(session).verify()
                await session.rollback()
            per_change[name][1] += 1
            if result.ok:
                missed.append({"seq": seq, "change": name})
                continue
            found += 1
            per_change[name][0] += 1
            exact += result.first_broken_seq == seq
    finally:
        await engine.dispose()
    return {
        "entries": total,
        "edits": EDITS,
        "found": found,
        "found_at_the_right_entry": exact,
        "missed": missed,
        "found_per_change": {name: f"{a} of {b}" for name, (a, b) in per_change.items()},
        "verify_s": round(verify_s, 3),
        "seed": SEED,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", required=True)
    result = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        **asyncio.run(run(parser.parse_args().database_url)),
    }
    out = REPO / "ml/reports/E7" / f"{datetime.now(UTC):%Y-%m-%d}" / "metrics.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
