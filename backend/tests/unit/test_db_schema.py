"""Unit tests for the SQLAlchemy ORM schema and Alembic 0001 offline SQL generation."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Numeric

from phero.infrastructure.db.orm import Base

EXPECTED_TABLES: set[str] = {
    "companies",
    "users",
    "otp_challenges",
    "shops",
    "collectors",
    "brands",
    "skus",
    "epr_obligations",
    "dropoffs",
    "dropoff_images",
    "detections",
    "dropoff_shares",
    "integrity_checks",
    "reviews",
    "payouts",
    "outbox",
    "ledger_entries",
    "ledger_anchors",
    "destinations",
    "vehicles",
    "pickup_routes",
    "pickups",
    "share_links",
    "epr_documents",
    "epr_chunks",
    "qa_logs",
    "llm_cache",
    "agent_runs",
    "agent_steps",
    "model_versions",
}


def test_orm_metadata_defines_all_30_tables() -> None:
    actual_tables = set(Base.metadata.tables.keys())
    assert actual_tables == EXPECTED_TABLES


def test_all_money_and_weight_columns_use_numeric_never_float() -> None:
    for table_name, table in Base.metadata.tables.items():
        for col in table.columns:
            if col.name == "kg" or col.name.endswith(("_kg", "_bdt", "_bdt_per_kg")):
                assert isinstance(col.type, Numeric), (
                    f"{table_name}.{col.name} must use Numeric, got {col.type!r}"
                )


def test_critical_constraints_and_indexes_exist() -> None:
    dropoffs = Base.metadata.tables["dropoffs"]
    dropoff_constraints = {c.name for c in dropoffs.constraints}
    dropoff_indexes = {ix.name for ix in dropoffs.indexes}
    assert "uq_dropoffs_shop_idempotency" in dropoff_constraints
    assert "ck_dropoffs_typed_kg_range" in dropoff_constraints
    assert "ix_dropoffs_held_status" in dropoff_indexes

    shares = Base.metadata.tables["dropoff_shares"]
    assert "uq_dropoff_shares_dropoff_brand_cat" in {ix.name for ix in shares.indexes}

    chunks = Base.metadata.tables["epr_chunks"]
    chunk_indexes = {ix.name for ix in chunks.indexes}
    assert "ix_epr_chunks_embedding_hnsw" in chunk_indexes
    assert "ix_epr_chunks_tsv_gin" in chunk_indexes


def test_alembic_0001_offline_upgrade_and_downgrade_sql(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend_root = Path(__file__).resolve().parents[2]

    cfg = Config()
    cfg.set_main_option("script_location", str(backend_root / "migrations"))
    cfg.set_main_option(
        "sqlalchemy.url",
        "postgresql+asyncpg://phero_app:phero@localhost:5432/phero",
    )

    command.upgrade(cfg, "head", sql=True)
    upgrade_sql = capsys.readouterr().out

    assert "CREATE EXTENSION IF NOT EXISTS vector" in upgrade_sql
    assert "CREATE EXTENSION IF NOT EXISTS citext" in upgrade_sql
    assert "CREATE TRIGGER ledger_no_update_delete" in upgrade_sql
    assert "CREATE VIEW v_collector_passport" in upgrade_sql
    assert "CREATE VIEW v_shop_daily" in upgrade_sql
    assert "CREATE VIEW v_bin_status" in upgrade_sql
    assert "CREATE TABLE ledger_entries" in upgrade_sql

    command.downgrade(cfg, "0001:base", sql=True)
    downgrade_sql = capsys.readouterr().out

    assert "DROP VIEW IF EXISTS v_collector_passport" in downgrade_sql
    assert "DROP TRIGGER IF EXISTS ledger_no_update_delete" in downgrade_sql
    assert "DROP TABLE ledger_entries" in downgrade_sql
