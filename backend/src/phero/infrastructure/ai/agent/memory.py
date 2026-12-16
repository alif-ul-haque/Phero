"""Agent memory: how a paused run is stored so it can continue hours later.

LangGraph saves the state after every step. Only the types listed here may be rebuilt from a
saved checkpoint, so a tampered checkpoint cannot create arbitrary Python objects.
"""

from __future__ import annotations

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from phero.application.ports.dropoffs import BrandShareRecord
from phero.application.ports.ml import Box, BrandPrediction, Detection, ImageRef, QualityResult
from phero.domain.model.verification import BrandSource, CheckOutcome, CheckResult, DetectorClass
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.decision_policy import Decision
from phero.domain.values import EprCategory, GeoPoint, Kg, PayoutStatus
from phero.infrastructure.ai.agent.dropoff.state import ReviewInput
from phero.infrastructure.ai.utils.telemetry import StepLog

CHECKPOINT_TYPES: tuple[type, ...] = (
    Box,
    BrandPrediction,
    BrandShareRecord,
    BrandSource,
    CheckOutcome,
    CheckResult,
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
