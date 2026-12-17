"""SQLAlchemy stores of the EPR assistant: the question log and the stored LLM answers."""

from __future__ import annotations

from dataclasses import asdict

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.assistant import LlmResult, QaLogRecord
from phero.infrastructure.db.orm import LlmCacheOrm, QaLogOrm


class SqlAlchemyQaLogRepository:
    """Writes one row of `qa_logs` per question (FR-QA-05)."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def add(self, record: QaLogRecord) -> None:
        answer = record.answer
        async with self._session_factory() as session:
            session.add(
                QaLogOrm(
                    company_id=record.company_id,
                    user_id=record.user_id,
                    question=record.question,
                    answer=answer.text,
                    citations=[{"ref": c.ref, "heading": c.heading} for c in answer.citations],
                    facts=[asdict(fact) for fact in answer.facts],
                    guard_passed=not answer.fallback,
                    attempts=answer.attempts,
                    llm_model=answer.model,
                    latency_ms=record.latency_ms,
                )
            )
            await session.commit()


class SqlAlchemyLlmCache:
    """Keeps answers in `llm_cache`, so the demo questions work without internet."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def get(self, key: str) -> LlmResult | None:
        async with self._session_factory() as session:
            row = await session.get(LlmCacheOrm, key)
        return None if row is None else LlmResult(text=row.response["text"], model=row.model)

    async def put(self, key: str, result: LlmResult) -> None:
        response = {"text": result.text}
        stmt = (
            insert(LlmCacheOrm)
            .values(key=key, model=result.model, response=response)
            .on_conflict_do_update(index_elements=[LlmCacheOrm.key], set_={"response": response})
        )
        async with self._session_factory() as session:
            await session.execute(stmt)
            await session.commit()
