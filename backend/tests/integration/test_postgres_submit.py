"""Uploads at the same moment on PostgreSQL (NFR-SCAL-01, AT-07). Found by the load test (E5)."""

from __future__ import annotations

import asyncio
import os
from decimal import Decimal
from uuid import uuid4

import numpy as np
import pytest

from phero.application.ports.auth import Principal
from phero.application.use_cases.dropoffs import SubmitDropoffInput
from phero.domain.values import RewardType, UserRole
from tests.agents.photos import jpeg
from tests.integration.server import Sessions, new_people, start_server

TEST_DB_URL = os.environ.get("PHERO_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not TEST_DB_URL, reason="Set PHERO_TEST_DATABASE_URL")


async def test_uploads_at_the_same_moment(sessions: Sessions) -> None:
    people = await new_people(sessions)
    server = start_server(TEST_DB_URL)
    collector = await server.collector_repo.get(people.collector_id)
    assert collector is not None
    photo = jpeg(np.full((90, 120, 3), 128, np.uint8))
    submit = server.submit_dropoff_use_case()
    shop = Principal(user_id=uuid4(), role=UserRole.SHOPKEEPER, shop_id=people.shop_id)

    async def send(key: str) -> tuple[str, bool]:
        data = SubmitDropoffInput(
            mat_photo_bytes=photo,
            scale_photo_bytes=photo,
            collector_phone=collector.phone.local,
            typed_kg=Decimal("2.000"),
            reward=RewardType.BKASH,
            idempotency_key=key,
        )
        result = await submit.execute(principal=shop, data=data)
        return result.dropoff.code, result.should_start_pipeline

    try:
        different = await asyncio.gather(*(send(str(uuid4())) for _ in range(5)))
        assert len({code for code, _ in different}) == 5
        assert all(started for _, started in different)

        key = str(uuid4())
        same = await asyncio.gather(*(send(key) for _ in range(5)))
        assert len({code for code, _ in same}) == 1
        assert sum(started for _, started in same) == 1
    finally:
        await server.shutdown()
