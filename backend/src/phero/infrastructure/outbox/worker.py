"""Outbox worker process entrypoint: `python -m phero.infrastructure.outbox.worker`."""

from __future__ import annotations

import asyncio
import contextlib
import signal

import structlog

from phero.config import Settings
from phero.container import Container

logger = structlog.get_logger(__name__)


async def run_worker_loop(
    container: Container,
    *,
    poll_interval_s: float = 1.0,
    batch_size: int = 20,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Continuously drain transactional outbox jobs until stop_event is set."""
    stop = stop_event or asyncio.Event()
    processor = container.process_outbox_batch_use_case()
    logger.info("outbox_worker_started", poll_interval_s=poll_interval_s, batch_size=batch_size)

    while not stop.is_set():
        try:
            result = await processor.execute(limit=batch_size)
            if result.claimed > 0:
                logger.info(
                    "outbox_batch_processed",
                    claimed=result.claimed,
                    succeeded=result.succeeded,
                    retried=result.retried,
                    failed=result.failed,
                )
        except Exception:
            logger.exception("outbox_batch_failed")

        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=poll_interval_s)

    logger.info("outbox_worker_stopped")


async def _main() -> None:
    settings = Settings()
    container = Container.from_settings(settings)
    await container.startup()
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop_event.set)

    try:
        await run_worker_loop(container, stop_event=stop_event)
    finally:
        await container.shutdown()


if __name__ == "__main__":
    asyncio.run(_main())
