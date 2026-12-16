"""Pipeline, image sanitization, and agent telemetry ports (BE-05, buildplan §3.7)."""

from __future__ import annotations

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


class AgentTelemetryRepository(Protocol):
    """Read-only port querying agent_steps rows for SSE progress streaming."""

    async def list_steps_for_dropoff(
        self,
        dropoff_id: UUID,
        *,
        after_id: int = 0,
    ) -> list[AgentStepRecord]: ...
