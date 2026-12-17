"""Agent memory: how a paused run is stored so it can continue hours later, after a restart too.

LangGraph saves the state after every step. Only the types listed here may be rebuilt from a
saved checkpoint, so a tampered checkpoint cannot create arbitrary Python objects.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from asyncpg.pgproto.pgproto import UUID as DatabaseUUID  # type: ignore[import-untyped]
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy.engine import make_url

from phero.application.ports.dropoffs import BrandShareRecord
from phero.application.ports.ml import Box, BrandPrediction, Detection, ImageRef, QualityResult
from phero.domain.model.verification import BrandSource, CheckOutcome, CheckResult, DetectorClass
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.decision_policy import Decision
from phero.domain.values import EprCategory, GeoPoint, Kg, PayoutStatus
from phero.infrastructure.ai.agent.dropoff.state import ReviewInput
from phero.infrastructure.ai.utils.telemetry import StepLog

_SETUP_LOCK = 8_203_001  # Any fixed number: only one process may create the tables.

CHECKPOINT_TYPES: tuple[type, ...] = (
    Box,
    BrandPrediction,
    BrandShareRecord,
    BrandSource,
    CheckOutcome,
    CheckResult,
    DatabaseUUID,  # IDs read from PostgreSQL; without it they come back as plain text.
    Decision,
    Detection,
    DetectorClass,
    EprCategory,
    GeoPoint,
    ImageRef,
    Kg,
    PayoutStatus,
    QualityResult,
    ReasonCode,
    ReviewInput,
    StepLog,
)


def checkpoint_serializer() -> JsonPlusSerializer:
    """Serializer shared by the in-memory and the PostgreSQL checkpointer."""
    return JsonPlusSerializer(allowed_msgpack_modules=CHECKPOINT_TYPES)


def in_memory_checkpointer() -> InMemorySaver:
    """Checkpointer for tests and local runs; paused runs are lost when the process stops."""
    return InMemorySaver(serde=checkpoint_serializer())


@asynccontextmanager
async def postgres_checkpointer(database_url: str) -> AsyncIterator[AsyncPostgresSaver]:
    """Checkpointer that survives restarts. Its tables live in their own `langgraph` schema.

    On Windows, psycopg needs asyncio's selector event loop; Linux and Docker work as they are.
    """
    url = make_url(database_url).set(drivername="postgresql")
    conninfo = url.render_as_string(hide_password=False)
    options: dict[str, Any] = {
        "autocommit": True,
        "prepare_threshold": 0,
        "row_factory": dict_row,
        "options": "-c search_path=langgraph",
    }
    async with AsyncConnectionPool[AsyncConnection[DictRow]](
        conninfo, min_size=1, max_size=4, open=False, kwargs=options
    ) as pool:
        saver = AsyncPostgresSaver(pool, serde=checkpoint_serializer())
        async with await AsyncConnection.connect(conninfo, autocommit=True) as setup:
            await setup.execute("SELECT pg_advisory_lock(%s)", (_SETUP_LOCK,))
            await setup.execute("CREATE SCHEMA IF NOT EXISTS langgraph")
            await saver.setup()  # Closing the connection frees the lock.
        yield saver
