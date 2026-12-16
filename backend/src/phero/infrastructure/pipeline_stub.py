"""Default no-op DropoffPipeline stub used until Tamim's LangGraph pipeline is plugged in."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import structlog

logger = structlog.get_logger(__name__)


class NoopDropoffPipeline:
    """Placeholder DropoffPipeline logging start/resume events before AG-01 integration."""

    async def start(self, dropoff_id: UUID) -> None:
        logger.info("dropoff_pipeline_stub_start", dropoff_id=str(dropoff_id))

    async def resume(self, dropoff_id: UUID, payload: dict[str, Any]) -> None:
        logger.info(
            "dropoff_pipeline_stub_resume",
            dropoff_id=str(dropoff_id),
            keys=sorted(payload.keys()),
        )
