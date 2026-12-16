"""Pipeline, image sanitization, and agent telemetry ports (BE-05, buildplan §3.7)."""

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class SanitizedImage:
    """Validated, metadata-stripped image bytes ready for object storage (NFR-SEC-04)."""

    data: bytes
    content_type: str
    sha256: str
    width: int
    height: int


class ImageSanitizer(Protocol):
    """Port for sniffing image format, guarding decompression bombs, and stripping EXIF."""

    def sanitize(self, raw: bytes, *, max_bytes: int) -> SanitizedImage: ...


class DropoffPipeline(Protocol):
    """Port implemented by Tamim's LangGraph drop-off graph (or stub during bootstrapping)."""

    async def start(self, dropoff_id: UUID) -> None: ...

    async def resume(self, dropoff_id: UUID, payload: dict[str, Any]) -> None: ...


@dataclass(frozen=True, slots=True)
class AgentStepRecord:
    """Single timed agent node execution step streamed over SSE (FR-DROP-06, FR-OPS-02)."""

    id: int
    node: str
    started_at: datetime
    duration_ms: int
    ok: bool
    summary: dict[str, Any]


class AgentRunRecorder(Protocol):
    """Writes `agent_runs` and `agent_steps` while an agent works (FR-OPS-02)."""

    async def start_run(self, *, graph: str, thread_id: str, entity_id: UUID) -> UUID:
        """Open a run. A run of the same thread still marked running was cut off: close it."""
        ...

    async def add_step(
        self,
        run_id: UUID,
        *,
        node: str,
        started_at: datetime,
        duration_ms: int,
        ok: bool,
        summary: dict[str, Any],
    ) -> None: ...

    async def finish_run(
        self,
        run_id: UUID,
        *,
        status: str,
        outcome: str | None = None,
        error: str | None = None,
    ) -> None: ...


class RunLock(Protocol):
    """Lets only one process work on a drop-off at a time."""

    def hold(self, entity_id: UUID, *, wait_s: float) -> AbstractAsyncContextManager[bool]:
        """Enter with True when the lock is ours, or False if it stayed busy for `wait_s`."""
        ...


class AgentTelemetryRepository(Protocol):
    """Port for recording agent_runs/agent_steps and reading steps for SSE streaming."""

    async def start_run(
        self,
        *,
        graph: str,
        thread_id: str,
        entity_id: UUID | None = None,
    ) -> UUID: ...

    async def record_step(
        self,
        run_id: UUID,
        *,
        node: str,
        started_at: datetime,
        duration_ms: int,
        ok: bool,
        summary: dict[str, Any] | None = None,
    ) -> AgentStepRecord: ...

    async def finish_run(
        self,
        run_id: UUID,
        *,
        status: str,
        total_ms: int,
        outcome: str | None = None,
        error: str | None = None,
    ) -> None: ...

    async def list_steps_for_dropoff(
        self,
        dropoff_id: UUID,
        *,
        after_id: int = 0,
    ) -> list[AgentStepRecord]: ...
