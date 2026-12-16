"""Shared set-up of the PostgreSQL tests."""

from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import AsyncIterator

import pytest

from phero.infrastructure.db.session import create_engine, create_session_factory
from tests.integration.server import Sessions, finish_leftovers

# psycopg (the agent's memory) cannot use the default event loop of Windows.
if sys.platform == "win32":

    @pytest.fixture(scope="session")
    def event_loop_policy() -> asyncio.AbstractEventLoopPolicy:
        return asyncio.WindowsSelectorEventLoopPolicy()


@pytest.fixture
async def sessions() -> AsyncIterator[Sessions]:
    engine = create_engine(os.environ["PHERO_TEST_DATABASE_URL"])
    factory = create_session_factory(engine)
    await finish_leftovers(factory)
    yield factory
    await finish_leftovers(factory)
    await engine.dispose()
