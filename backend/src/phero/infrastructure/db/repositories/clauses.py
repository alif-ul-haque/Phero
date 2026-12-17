"""SQLAlchemy store and search of the EPR clauses (AG-05, FR-QA-01)."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import uuid4

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.assistant import Clause, FoundClause, Lang
from phero.infrastructure.db.orm import EprChunkOrm, EprDocumentOrm


class SqlAlchemyClauseIndex:
    """Searches `epr_chunks` with pgvector (meaning) and PostgreSQL text search (words)."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def nearest(
        self, embedding: Sequence[float], *, lang: Lang, limit: int
    ) -> list[FoundClause]:
        distance = EprChunkOrm.embedding.cosine_distance(list(embedding))
        stmt = (
            select(EprChunkOrm, EprDocumentOrm.source_url, distance)
            .join(EprDocumentOrm, EprDocumentOrm.id == EprChunkOrm.document_id)
            .where(EprChunkOrm.lang == lang, EprChunkOrm.embedding.is_not(None))
            .order_by(distance, EprChunkOrm.clause_ref)
            .limit(limit)
        )
        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()
        return [FoundClause(_clause(row, source), float(dist)) for row, source, dist in rows]

    async def by_words(self, words: Sequence[str], *, lang: Lang, limit: int) -> list[Clause]:
        if not words:
            return []
        # One word per query part, so nothing a person types is read as search syntax.
        query: ColumnElement[object] = func.plainto_tsquery("simple", words[0])
        for word in words[1:]:
            query = query.op("||")(func.plainto_tsquery("simple", word))
        rank = func.ts_rank(EprChunkOrm.tsv, query)
        stmt = (
            select(EprChunkOrm, EprDocumentOrm.source_url)
            .join(EprDocumentOrm, EprDocumentOrm.id == EprChunkOrm.document_id)
            .where(EprChunkOrm.lang == lang, EprChunkOrm.tsv.op("@@")(query))
            .order_by(rank.desc(), EprChunkOrm.clause_ref)
            .limit(limit)
        )
        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()
        return [_clause(row, source) for row, source in rows]

    async def by_refs(self, refs: Sequence[str], *, lang: Lang) -> list[Clause]:
        stmt = (
            select(EprChunkOrm, EprDocumentOrm.source_url)
            .join(EprDocumentOrm, EprDocumentOrm.id == EprChunkOrm.document_id)
            .where(EprChunkOrm.lang == lang, EprChunkOrm.clause_ref.in_(refs))
        )
        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()
        return [_clause(row, source) for row, source in rows]

    async def replace_all(
        self,
        *,
        title: str,
        sha256: str,
        clauses: Sequence[Clause],
        embeddings: Sequence[Sequence[float]] | None,
    ) -> None:
        """Swap the whole set in one transaction, so a search never sees half of it."""
        documents: dict[tuple[str, str | None], EprDocumentOrm] = {}
        async with self._session_factory() as session, session.begin():
            await session.execute(delete(EprDocumentOrm))
            for clause in clauses:
                key = (clause.lang, clause.source)
                if key not in documents:
                    documents[key] = EprDocumentOrm(
                        id=uuid4(),
                        title=title,
                        lang=clause.lang,
                        source_url=clause.source,
                        sha256=sha256,
                    )
            session.add_all(documents.values())
            await session.flush()
            session.add_all(
                EprChunkOrm(
                    document_id=documents[(clause.lang, clause.source)].id,
                    clause_ref=clause.ref,
                    lang=clause.lang,
                    heading=clause.heading,
                    text=clause.text,
                    embedding=list(embeddings[number]) if embeddings is not None else None,
                )
                for number, clause in enumerate(clauses)
            )


def _clause(row: EprChunkOrm, source: str | None) -> Clause:
    return Clause(
        ref=row.clause_ref,
        lang="bn" if row.lang == "bn" else "en",
        heading=row.heading or "",
        text=row.text,
        source=source,
    )
