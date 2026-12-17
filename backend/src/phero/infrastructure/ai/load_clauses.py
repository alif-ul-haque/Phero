"""Loads the EPR clauses into the database: `python -m phero.infrastructure.ai.load_clauses`.

Running it again replaces the old clauses.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import unicodedata
from collections.abc import Sequence
from pathlib import Path

from phero.application.ports.assistant import Clause, ClauseIndex, TextEmbedder
from phero.config import Settings
from phero.domain.services.answer_guards import find_citations, plain_digits
from phero.infrastructure.ai.models import open_embedder
from phero.infrastructure.db.repositories.clauses import SqlAlchemyClauseIndex
from phero.infrastructure.db.session import create_engine, create_session_factory

TITLE = (
    "Extended Producer Responsibility Guidelines for Plastic Waste Management, 2026 "
    "(S.R.O. No. 293-Law/2026)"
)
GAZETTE = (
    "https://www.dpp.gov.bd/bgpress/bangla/index.php/home/download_file/gazettes/62642_41454.pdf"
)
_ANNEX = "পরিশিষ্ট-"


def citation_ref(gazette_ref: str) -> str:
    """How answers cite a clause: ১০(১) becomes EPR-10(1), পরিশিষ্ট-চ becomes EPR-চ."""
    ref = "EPR-" + plain_digits(gazette_ref).strip().removeprefix(_ANNEX)
    if find_citations(ref) != [ref]:
        raise ValueError(f"{gazette_ref!r} is not numbered like the gazette")
    return ref


def read_clauses(path: Path) -> list[Clause]:
    """Read and check the file. Every ref needs exactly one text per language."""
    clauses: list[Clause] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if row["lang"] not in ("bn", "en") or not row["text"].strip() or not row["heading"].strip():
            raise ValueError(f"{path.name}, line {number}: needs lang bn or en, heading and text")
        clauses.append(
            Clause(
                ref=citation_ref(row["ref"]),
                lang=row["lang"],
                heading=unicodedata.normalize("NFC", row["heading"]),
                text=unicodedata.normalize("NFC", row["text"]),
                source=row.get("source", GAZETTE),
            )
        )
    pairs = {(clause.ref, clause.lang) for clause in clauses}
    refs = {clause.ref for clause in clauses}
    if len(pairs) != len(clauses) or len(pairs) != 2 * len(refs):
        raise ValueError(f"{path.name}: every ref must appear once in bn and once in en")
    return clauses


def passage(clause: Clause) -> str:
    """The text that is searched by meaning."""
    return f"{clause.heading}. {clause.text}"


async def load_clauses(
    path: Path, *, index: ClauseIndex, embedder: TextEmbedder | None
) -> Sequence[Clause]:
    clauses = read_clauses(path)
    embeddings = (
        await embedder.embed_passages([passage(clause) for clause in clauses])
        if embedder is not None
        else None
    )
    await index.replace_all(
        title=TITLE,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        clauses=clauses,
        embeddings=embeddings,
    )
    return clauses


async def _main() -> None:
    settings = Settings()
    embedder = open_embedder(settings)
    engine = create_engine(settings.database_url)
    try:
        clauses = await load_clauses(
            Path(settings.epr_clauses_file),
            index=SqlAlchemyClauseIndex(create_session_factory(engine)),
            embedder=embedder,
        )
    finally:
        await engine.dispose()
    print(f"{len(clauses)} clauses loaded")
    if embedder is None:
        print("Without the embedding model: the search uses words only until you load them again")


if __name__ == "__main__":
    asyncio.run(_main())
