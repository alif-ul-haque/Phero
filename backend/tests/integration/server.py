"""The real server parts on PostgreSQL, with photos on local disk and stand-in models."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import numpy as np
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.dropoffs import DropoffImageRecord, DropoffRecord
from phero.config import Settings
from phero.container import Container
from phero.domain.values import DropoffStatus, Kg, RewardType
from phero.infrastructure.ai.agent.executor import DropoffAgentExecutor
from phero.infrastructure.db.orm import (
    CollectorOrm,
    DropoffImageOrm,
    DropoffOrm,
    OutboxOrm,
    ShopOrm,
)
from tests.agents.photos import Photo, jpeg
from tests.agents.world import MAT_ITEMS, brand
from tests.fakes.ml import FakeBrandRecognizer, FakeDetector

Sessions = async_sessionmaker[AsyncSession]


def start_server(database_url: str, *, models_ready: bool = False) -> Container:
    """The container exactly as the API builds it."""
    server = Container.from_settings(
        Settings(app_env="dev", database_url=database_url, s3_endpoint="")
    )
    if models_ready:
        assert isinstance(server.pipeline, DropoffAgentExecutor)
        nodes = server.pipeline._nodes
        nodes._detector = FakeDetector(MAT_ITEMS)
        nodes._brand_recognizer = FakeBrandRecognizer([brand(None)] * len(MAT_ITEMS))
    return server


@dataclass(frozen=True)
class People:
    """A new shop and collector, so drop-offs of other tests do not count for their limits."""

    shop_id: UUID
    collector_id: UUID


async def finish_leftovers(sessions: Sessions) -> None:
    """Half done drop-offs, waiting messages and old piles would take part in the next test."""
    async with sessions() as session:
        # Among hundreds of old piles, one may look like a new one by chance.
        await session.execute(update(DropoffImageOrm).values(phash_masked=None))
        await session.execute(
            update(DropoffOrm)
            .where(DropoffOrm.status.in_(["received", "processing"]))
            .values(status="rejected")
        )
        await session.execute(
            update(OutboxOrm).where(OutboxOrm.status != "done").values(status="done")
        )
        await session.commit()


async def new_people(sessions: Sessions) -> People:
    people = People(uuid4(), uuid4())
    digits = f"{people.collector_id.int % 10**8:08d}"
    async with sessions() as session:
        session.add(
            ShopOrm(
                id=people.shop_id,
                code=f"S-T{people.shop_id.hex[:8]}",
                name="Test shop",
                owner_name="Owner",
                phone=f"+88018{digits}",
                thana="Mirpur",
                address="Road 1",
                lat=23.8069,
                lng=90.3687,
                status="approved",
            )
        )
        await session.flush()
        session.add(
            CollectorOrm(
                id=people.collector_id,
                code=f"P-T{people.collector_id.hex[:8]}",
                phone=f"+88017{digits}",
                name="Collector",
                payout_msisdn=f"+88017{digits}",
                registered_shop_id=people.shop_id,
            )
        )
        await session.commit()
    return people


async def upload(server: Container, people: People, photo: Photo, **changes: Any) -> UUID:
    """Store a drop-off as the upload endpoint does. The agent is started by the test."""
    dropoff_id = uuid4()
    record = DropoffRecord(
        id=dropoff_id,
        code=f"D-T{dropoff_id.hex[:8]}",
        shop_id=people.shop_id,
        collector_id=people.collector_id,
        typed_kg=Kg(Decimal("2.000")),
        all_items_on_mat=False,
        reward=RewardType.BKASH,
        status=DropoffStatus.RECEIVED,
        idempotency_key=str(uuid4()),
        received_at=datetime.now(UTC),
    )
    mat = await store_photo(server, dropoff_id, photo)
    noise = np.random.default_rng(dropoff_id.int).integers(0, 255, (90, 120, 3), np.uint8)
    scale = await store_photo(server, dropoff_id, noise, kind="scale")
    async with server.uow_factory() as uow:
        await uow.dropoffs.add(replace(record, **changes))
        await uow.dropoffs.add_images(dropoff_id, [mat, scale])
        await uow.commit()
    return dropoff_id


async def store_photo(
    server: Container, dropoff_id: UUID, photo: Photo, *, attempt: int = 0, kind: str = "mat"
) -> DropoffImageRecord:
    data, key = jpeg(photo), f"dropoffs/{dropoff_id}/{kind}_{attempt}.jpg"
    await server.storage.put(key, data, "image/jpeg")
    return DropoffImageRecord(
        uuid4(), dropoff_id, kind, attempt, key, hashlib.sha256(data).hexdigest()
    )


async def read(server: Container, dropoff_id: UUID) -> DropoffRecord:
    async with server.uow_factory() as uow:
        record = await uow.dropoffs.get(dropoff_id)
    assert record is not None
    return record
