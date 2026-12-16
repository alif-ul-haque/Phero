"""Runs the drop-off agent for the API: start, continue after a pause, recover after a crash."""

from __future__ import annotations

import asyncio
import contextlib
from collections import Counter
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from typing import Any
from uuid import UUID

import structlog
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, StateSnapshot

from phero.application.ports.dropoffs import DropoffImageRecord
from phero.application.ports.ml import ImageRef
from phero.application.ports.network import CollectorRepository, ShopRepository
from phero.application.ports.pipeline import AgentRunRecorder, RunLock
from phero.application.ports.uow import UnitOfWork
from phero.domain.errors import ConflictError, NotFoundError
from phero.domain.values import DropoffStatus, GeoPoint
from phero.infrastructure.ai.agent.dropoff.agent import build_dropoff_agent
from phero.infrastructure.ai.agent.dropoff.nodes import DropoffNodes
from phero.infrastructure.ai.agent.dropoff.state import DropoffInput, DropoffState

logger = structlog.get_logger(__name__)

# Statuses from which a drop-off may enter the agent for the first time.
_STARTABLE = (DropoffStatus.RECEIVED, DropoffStatus.PROCESSING, DropoffStatus.APPROVED)
_MAX_SWEEP_FAILURES = 3

type DropoffAgent = CompiledStateGraph[DropoffState, Any, Any, Any]


class DropoffAgentExecutor:
    """The `DropoffPipeline` used by the API, backed by the LangGraph agent.

    Only one process works on a drop-off at a time, and the saved checkpoint decides where it
    continues. So `start` and `resume` are safe to call twice or after a crash.
    """

    def __init__(
        self,
        *,
        nodes: DropoffNodes,
        open_memory: Callable[[], AbstractAsyncContextManager[BaseCheckpointSaver[Any]]],
        uow_factory: Callable[[], UnitOfWork],
        shop_repo: ShopRepository,
        collector_repo: CollectorRepository,
        recorder: AgentRunRecorder,
        lock: RunLock,
        max_parallel_runs: int = 4,
        lock_wait_s: float = 10.0,
        sweep_interval_s: float = 60.0,
    ) -> None:
        self._nodes = nodes
        self._open_memory = open_memory
        self._uow_factory = uow_factory
        self._shop_repo = shop_repo
        self._collector_repo = collector_repo
        self._recorder = recorder
        self._lock = lock
        self._slots = asyncio.Semaphore(max_parallel_runs)
        self._lock_wait_s = lock_wait_s
        self._sweep_interval_s = sweep_interval_s

        self._agent: DropoffAgent | None = None
        self._opening = asyncio.Lock()
        self._resources = AsyncExitStack[bool | None]()
        self._sweeper: asyncio.Task[None] | None = None
        self._failures: Counter[UUID] = Counter()

    # ------------------------------------------------------------------ called by the API

    async def start(self, dropoff_id: UUID) -> None:
        """Run a new drop-off until it ends or needs a person."""
        await self._run(dropoff_id, None, wait_s=self._lock_wait_s)

    async def resume(self, dropoff_id: UUID, payload: dict[str, Any]) -> None:
        """Continue a paused drop-off with the admin's decision or the new photo."""
        await self._run(dropoff_id, payload, wait_s=self._lock_wait_s)

    # ------------------------------------------------------------------ recovery

    def start_sweeper(self) -> None:
        """Look for interrupted drop-offs now and then once per interval."""
        if self._sweeper is None:
            self._sweeper = asyncio.create_task(self._sweep_forever())

    async def sweep(self) -> None:
        """Continue drop-offs whose process stopped before the agent was done."""
        async with self._uow_factory() as uow:
            unfinished = await uow.dropoffs.list_unfinished()
        for dropoff_id in unfinished:
            if self._failures[dropoff_id] < _MAX_SWEEP_FAILURES:
                await self._run(dropoff_id, None, wait_s=0)

    async def close(self) -> None:
        """Stop the sweeper and close the agent's memory."""
        if self._sweeper is not None:
            self._sweeper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._sweeper
            self._sweeper = None
        await self._resources.aclose()
        self._agent = None

    async def _sweep_forever(self) -> None:
        while True:
            try:
                await self.sweep()
            except Exception as exc:
                # Usually the database is not up yet; the next round tries again.
                logger.warning("agent_sweep_failed", error=type(exc).__name__)
            await asyncio.sleep(self._sweep_interval_s)

    # ------------------------------------------------------------------ one run

    async def _run(self, dropoff_id: UUID, answer: dict[str, Any] | None, *, wait_s: float) -> None:
        """Never raises: this is a background job, and the sweeper tries again later."""
        try:
            async with self._slots, self._lock.hold(dropoff_id, wait_s=wait_s) as ours:
                if ours:
                    await self._work(dropoff_id, answer)
            self._failures.pop(dropoff_id, None)
        except Exception:
            self._failures[dropoff_id] += 1
            logger.exception("agent_run_failed", dropoff_id=str(dropoff_id))

    async def _work(self, dropoff_id: UUID, answer: dict[str, Any] | None) -> None:
        agent = await self._get_agent()
        config: Any = {"configurable": {"thread_id": str(dropoff_id)}}
        while True:
            saved = await agent.aget_state(config)
            value: DropoffInput | Command[Any] | None
            if not saved.values:
                value = await self._load_input(dropoff_id)
            elif saved.interrupts:
                answer = answer or await self._find_answer(dropoff_id, saved)
                if answer is None:
                    return  # Still waiting for a person.
                value = Command(resume=answer)
            elif saved.next:
                value = None  # Cut off earlier: continue after the last saved step.
            else:
                return  # Finished.
            answer = None
            await self._stream(agent, config, dropoff_id, value)

    async def _stream(
        self,
        agent: DropoffAgent,
        config: Any,
        dropoff_id: UUID,
        value: DropoffInput | Command[Any] | None,
    ) -> None:
        """Run until the next pause or the end, saving each step for live progress."""
        run_id = await self._safely(
            self._recorder.start_run(
                graph="dropoff", thread_id=str(dropoff_id), entity_id=dropoff_id
            )
        )
        try:
            # "sync" saves every step before the next one starts, so a crash repeats at most one.
            async for event in agent.astream(
                value, config, stream_mode="updates", durability="sync"
            ):
                for update in event.values():
                    if run_id is None or not isinstance(update, dict):
                        continue
                    for step in update.get("steps", []):
                        await self._safely(
                            self._recorder.add_step(
                                run_id,
                                node=step.node,
                                started_at=step.started_at,
                                duration_ms=step.duration_ms,
                                ok=step.ok,
                                summary=step.summary,
                            )
                        )
        except Exception as exc:
            if run_id is not None:
                await self._safely(
                    self._recorder.finish_run(run_id, status="failed", error=type(exc).__name__)
                )
            raise

        if run_id is not None:
            paused = bool((await agent.aget_state(config)).interrupts)
            async with self._uow_factory() as uow:
                record = await uow.dropoffs.get(dropoff_id)
            await self._safely(
                self._recorder.finish_run(
                    run_id,
                    status="paused" if paused else "finished",
                    outcome=record.status.value if record is not None else None,
                )
            )

    async def _get_agent(self) -> DropoffAgent:
        """Open the memory on first use, so the API can start before the database is ready."""
        async with self._opening:
            if self._agent is None:
                memory = await self._resources.enter_async_context(self._open_memory())
                self._agent = build_dropoff_agent(self._nodes, checkpointer=memory)
            return self._agent

    async def _load_input(self, dropoff_id: UUID) -> DropoffInput:
        async with self._uow_factory() as uow:
            await uow.dropoffs.mark_processing(dropoff_id)
            record = await uow.dropoffs.get(dropoff_id)
            images = await uow.dropoffs.list_images(dropoff_id)
            await uow.commit()
        if record is None:
            raise NotFoundError("Drop-off not found.")
        if record.status not in _STARTABLE:
            raise ConflictError(f"Drop-off {record.code} is already '{record.status.value}'.")

        mat = _latest(images, "mat")
        scale = _latest(images, "scale")
        shop = await self._shop_repo.get(record.shop_id)
        collector = await self._collector_repo.get(record.collector_id)
        if mat is None or shop is None or collector is None:
            raise NotFoundError(f"Drop-off {record.code} has no mat photo, shop or collector.")

        gps = None
        if record.gps_lat is not None and record.gps_lng is not None:
            gps = GeoPoint(record.gps_lat, record.gps_lng)
        return {
            "dropoff_id": record.id,
            "dropoff_code": record.code,
            "shop_id": shop.id,
            "shop_code": shop.code,
            "collector_id": collector.id,
            "collector_code": collector.code,
            "typed_kg": record.typed_kg,
            "all_items_on_mat": record.all_items_on_mat,
            "mat_image": ImageRef(mat.storage_key, mat.sha256),
            "scale_image": ImageRef(scale.storage_key, scale.sha256) if scale else None,
            "gps": gps,
            "received_at": record.received_at,
            "exif_taken_at": record.exif_taken_at,
            "retakes": record.retakes,
        }

    async def _find_answer(self, dropoff_id: UUID, saved: StateSnapshot) -> dict[str, Any] | None:
        """Rebuild an answer that was stored but never reached the agent, e.g. after a restart."""
        kind = saved.interrupts[0].value["kind"]
        async with self._uow_factory() as uow:
            if kind == "review":
                review = await uow.dropoffs.find_review(dropoff_id)
                if review is None:
                    return None
                return {"decision": review.decision, "reviewer_id": str(review.reviewer_id)}
            record = await uow.dropoffs.get(dropoff_id)
            mat = _latest(await uow.dropoffs.list_images(dropoff_id), "mat")
        if record is None or mat is None or mat.attempt <= saved.values["retakes"]:
            return None
        taken_at = record.exif_taken_at
        return {
            "mat_image": {"storage_key": mat.storage_key, "sha256": mat.sha256},
            "exif_taken_at": taken_at.isoformat() if taken_at is not None else None,
        }

    async def _safely[T](self, write: Awaitable[T]) -> T | None:
        """Progress logs are useful, but losing one must never stop a payment."""
        try:
            return await write
        except Exception as exc:
            logger.warning("agent_telemetry_failed", error=type(exc).__name__)
            return None


def _latest(images: list[DropoffImageRecord], kind: str) -> DropoffImageRecord | None:
    return max((i for i in images if i.kind == kind), key=lambda i: i.attempt, default=None)
