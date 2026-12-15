"""Initial Phero schema v1: 30 tables, pgvector/citext, append-only ledger trigger, views.

Revision ID: 0001
Revises:
Create Date: 2026-12-15
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from phero.infrastructure.db.orm import Citext

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ENUMS: list[tuple[str, tuple[str, ...]]] = [
    ("user_role", ("shopkeeper", "brand", "admin")),
    ("company_kind", ("producer", "brand_owner", "importer", "pro")),
    ("shop_status", ("pending", "approved", "rejected", "suspended")),
    ("reward_type", ("bkash", "discount")),
    (
        "dropoff_status",
        (
            "received",
            "processing",
            "retake_requested",
            "held",
            "blocked",
            "approved",
            "paid",
            "payout_failed",
            "rejected",
        ),
    ),
    ("image_kind", ("mat", "scale")),
    ("brand_source", ("classifier", "ocr", "knn", "unknown")),
    ("check_result", ("pass", "warn", "hold", "block")),
    ("review_decision", ("approve", "reject")),
    ("payout_provider", ("bkash_sandbox", "simulated", "voucher")),
    ("payout_status", ("pending", "sent", "failed")),
    ("outbox_topic", ("sms.send", "payout.retry")),
    ("outbox_status", ("pending", "processing", "done", "failed")),
    ("epr_category", ("rigid", "flexible", "eps", "single_use", "other")),
    ("pack_type", ("mono_film", "multilayer", "pet", "rigid_other", "other")),
    ("destination_kind", ("recycler", "energy_recovery")),
    (
        "ledger_event",
        (
            "DROPOFF_ACCEPTED",
            "DROPOFF_HELD",
            "DROPOFF_BLOCKED",
            "REVIEW_DECIDED",
            "PAYOUT_SENT",
            "PICKUP_COLLECTED",
            "BATCH_DELIVERED",
        ),
    ),
]


def _enum(name: str, values: tuple[str, ...]) -> postgresql.ENUM:
    return postgresql.ENUM(*values, name=name, create_type=False)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    for enum_name, values in _ENUMS:
        vals_sql = ", ".join(f"'{v}'" for v in values)
        op.execute(f"CREATE TYPE {enum_name} AS ENUM ({vals_sql})")

    enum_map = {name: _enum(name, vals) for name, vals in _ENUMS}
    uuid_t = postgresql.UUID(as_uuid=True)
    ts_t = sa.DateTime(timezone=True)
    now_fn = sa.func.now()

    # 1. Identity and network
    op.create_table(
        "companies",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", enum_map["company_kind"], nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "users",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("role", enum_map["user_role"], nullable=False),
        sa.Column("phone", sa.Text(), unique=True, nullable=True),
        sa.Column("email", Citext(), unique=True, nullable=True),
        sa.Column("password_hash", sa.Text(), nullable=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column(
            "company_id",
            uuid_t,
            sa.ForeignKey("companies.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
        sa.CheckConstraint("phone IS NOT NULL OR email IS NOT NULL", name="phone_or_email_present"),
    )

    op.create_table(
        "otp_challenges",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("phone", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", ts_t, nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("consumed_at", ts_t, nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index(
        "ix_otp_challenges_phone_created_at",
        "otp_challenges",
        ["phone", sa.text("created_at DESC")],
    )

    op.create_table(
        "shops",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("code", sa.Text(), unique=True, nullable=False),
        sa.Column(
            "owner_user_id",
            uuid_t,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("owner_name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=False),
        sa.Column("thana", sa.Text(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("lat", sa.Double(), nullable=False),
        sa.Column("lng", sa.Double(), nullable=False),
        sa.Column("status", enum_map["shop_status"], nullable=False, server_default="pending"),
        sa.Column("bin_capacity_kg", sa.Numeric(8, 3), nullable=False, server_default="50.000"),
        sa.Column("bin_current_kg", sa.Numeric(8, 3), nullable=False, server_default="0.000"),
        sa.Column("commission_bdt_per_kg", sa.Numeric(8, 2), nullable=False, server_default="3.00"),
        sa.Column("applied_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("approved_at", ts_t, nullable=True),
        sa.Column(
            "approved_by",
            uuid_t,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index("ix_shops_status", "shops", ["status"])

    op.create_table(
        "collectors",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("code", sa.Text(), unique=True, nullable=False),
        sa.Column("phone", sa.Text(), unique=True, nullable=True),
        sa.Column("phone_hash", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("payout_msisdn", sa.Text(), nullable=True),
        sa.Column("reward_pref", enum_map["reward_type"], nullable=False, server_default="bkash"),
        sa.Column(
            "registered_shop_id",
            uuid_t,
            sa.ForeignKey("shops.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("daily_cap_kg", sa.Numeric(7, 3), nullable=False, server_default="15.000"),
        sa.Column("consent_at", ts_t, nullable=True),
        sa.Column("erased_at", ts_t, nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "brands",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "company_id",
            uuid_t,
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key", sa.Text(), unique=True, nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("name_bn", sa.Text(), nullable=False),
        sa.Column("color", sa.Text(), nullable=False, server_default="#0F766E"),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "skus",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "brand_id",
            uuid_t,
            sa.ForeignKey("brands.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("pack_type", enum_map["pack_type"], nullable=False),
        sa.Column("epr_category", enum_map["epr_category"], nullable=False),
        sa.Column("unit_weight_g", sa.Numeric(8, 2), nullable=False),
        sa.Column("detector_class", sa.Text(), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "epr_obligations",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "company_id",
            uuid_t,
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("epr_year", sa.Integer(), nullable=False),
        sa.Column("category", enum_map["epr_category"], nullable=False),
        sa.Column("placed_on_market_kg", sa.Numeric(12, 3), nullable=False),
        sa.Column("collect_target_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("recycle_target_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
        sa.UniqueConstraint(
            "company_id", "epr_year", "category", name="uq_epr_obligations_company_year_cat"
        ),
    )

    # 2. Drop-offs and evidence
    op.create_table(
        "dropoffs",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("code", sa.Text(), unique=True, nullable=False),
        sa.Column(
            "shop_id",
            uuid_t,
            sa.ForeignKey("shops.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "collector_id",
            uuid_t,
            sa.ForeignKey("collectors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("typed_kg", sa.Numeric(7, 3), nullable=False),
        sa.Column(
            "all_items_on_mat", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("reward", enum_map["reward_type"], nullable=False),
        sa.Column("status", enum_map["dropoff_status"], nullable=False, server_default="received"),
        sa.Column(
            "reasons",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column("anomaly_score", sa.REAL(), nullable=True),
        sa.Column("expected_kg", sa.Numeric(7, 3), nullable=True),
        sa.Column("scale_kg", sa.Numeric(7, 3), nullable=True),
        sa.Column("gps_lat", sa.Double(), nullable=True),
        sa.Column("gps_lng", sa.Double(), nullable=True),
        sa.Column("gps_distance_m", sa.REAL(), nullable=True),
        sa.Column("exif_taken_at", ts_t, nullable=True),
        sa.Column("captured_at", ts_t, nullable=True),
        sa.Column("received_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("decided_at", ts_t, nullable=True),
        sa.Column("payout_bdt", sa.Numeric(10, 2), nullable=True),
        sa.Column("commission_bdt", sa.Numeric(10, 2), nullable=True),
        sa.Column("retakes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("agent_thread_id", sa.Text(), nullable=True),
        sa.Column(
            "model_versions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("seed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
        sa.UniqueConstraint("shop_id", "idempotency_key", name="uq_dropoffs_shop_idempotency"),
        sa.CheckConstraint("typed_kg >= 0.05 AND typed_kg <= 50", name="typed_kg_range"),
    )
    op.create_index(
        "ix_dropoffs_shop_received_at", "dropoffs", ["shop_id", sa.text("received_at DESC")]
    )
    op.create_index(
        "ix_dropoffs_collector_received_at",
        "dropoffs",
        ["collector_id", sa.text("received_at DESC")],
    )
    op.create_index(
        "ix_dropoffs_held_status",
        "dropoffs",
        [sa.text("received_at DESC")],
        postgresql_where=sa.text("status = 'held'"),
    )

    op.create_table(
        "dropoff_images",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "dropoff_id",
            uuid_t,
            sa.ForeignKey("dropoffs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", enum_map["image_kind"], nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("phash_masked", sa.BigInteger(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("blur_score", sa.REAL(), nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index("ix_dropoff_images_sha256", "dropoff_images", ["sha256"])
    op.create_index("ix_dropoff_images_dropoff_id", "dropoff_images", ["dropoff_id"])

    op.create_table(
        "detections",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "image_id",
            uuid_t,
            sa.ForeignKey("dropoff_images.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("cls", sa.Text(), nullable=False),
        sa.Column("conf", sa.REAL(), nullable=False),
        sa.Column("x1", sa.REAL(), nullable=False),
        sa.Column("y1", sa.REAL(), nullable=False),
        sa.Column("x2", sa.REAL(), nullable=False),
        sa.Column("y2", sa.REAL(), nullable=False),
        sa.Column(
            "brand_id",
            uuid_t,
            sa.ForeignKey("brands.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "sku_id",
            uuid_t,
            sa.ForeignKey("skus.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("brand_conf", sa.REAL(), nullable=True),
        sa.Column(
            "brand_source", enum_map["brand_source"], nullable=False, server_default="unknown"
        ),
        sa.Column("model_version", sa.Text(), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index("ix_detections_image_id", "detections", ["image_id"])

    op.create_table(
        "dropoff_shares",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "dropoff_id",
            uuid_t,
            sa.ForeignKey("dropoffs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "brand_id",
            uuid_t,
            sa.ForeignKey("brands.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "sku_id",
            uuid_t,
            sa.ForeignKey("skus.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("epr_category", enum_map["epr_category"], nullable=False),
        sa.Column("items", sa.Integer(), nullable=False),
        sa.Column("share_pct", sa.Numeric(6, 2), nullable=False),
        sa.Column("kg", sa.Numeric(10, 4), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index(
        "uq_dropoff_shares_dropoff_brand_cat",
        "dropoff_shares",
        [
            "dropoff_id",
            sa.text("coalesce(brand_id, '00000000-0000-0000-0000-000000000000'::uuid)"),
            "epr_category",
        ],
        unique=True,
    )

    op.create_table(
        "integrity_checks",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "dropoff_id",
            uuid_t,
            sa.ForeignKey("dropoffs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("result", enum_map["check_result"], nullable=False),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("threshold", sa.Text(), nullable=True),
        sa.Column("detail", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index("ix_integrity_checks_dropoff_id", "integrity_checks", ["dropoff_id"])

    op.create_table(
        "reviews",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "dropoff_id",
            uuid_t,
            sa.ForeignKey("dropoffs.id", ondelete="CASCADE"),
            unique=True,
            nullable=False,
        ),
        sa.Column(
            "reviewer_id",
            uuid_t,
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("decision", enum_map["review_decision"], nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("decided_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    # 3. Money, messages, ledger
    op.create_table(
        "payouts",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "dropoff_id",
            uuid_t,
            sa.ForeignKey("dropoffs.id", ondelete="RESTRICT"),
            unique=True,
            nullable=False,
        ),
        sa.Column("provider", enum_map["payout_provider"], nullable=False),
        sa.Column("idempotency_key", sa.Text(), unique=True, nullable=False),
        sa.Column("amount_bdt", sa.Numeric(10, 2), nullable=False),
        sa.Column("msisdn_masked", sa.Text(), nullable=False),
        sa.Column("status", enum_map["payout_status"], nullable=False, server_default="pending"),
        sa.Column("provider_ref", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("requested_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("completed_at", ts_t, nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "outbox",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("topic", enum_map["outbox_topic"], nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("status", enum_map["outbox_status"], nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("available_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("processed_at", ts_t, nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index("ix_outbox_status_available_at", "outbox", ["status", "available_at"])

    op.create_table(
        "ledger_entries",
        sa.Column("seq", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("event_type", enum_map["ledger_event"], nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", uuid_t, nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("payload_sha256", sa.Text(), nullable=False),
        sa.Column(
            "image_sha256",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column("prev_hash", sa.Text(), nullable=False),
        sa.Column("hash", sa.Text(), unique=True, nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.execute(
        """
        CREATE FUNCTION ledger_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION 'ledger_entries is append-only';
        END $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER ledger_no_update_delete
          BEFORE UPDATE OR DELETE ON ledger_entries
          FOR EACH ROW EXECUTE FUNCTION ledger_append_only()
        """
    )

    op.create_table(
        "ledger_anchors",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("last_seq", sa.BigInteger(), nullable=False),
        sa.Column("last_hash", sa.Text(), nullable=False),
        sa.Column("published_ref", sa.Text(), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    # 4. Logistics, audit, knowledge, telemetry
    op.create_table(
        "destinations",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", enum_map["destination_kind"], nullable=False),
        sa.Column("lat", sa.Double(), nullable=False),
        sa.Column("lng", sa.Double(), nullable=False),
        sa.Column("accepts", postgresql.ARRAY(enum_map["pack_type"]), nullable=False),
        sa.Column("price_bdt_per_kg", sa.Numeric(8, 2), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "vehicles",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("capacity_kg", sa.Numeric(8, 3), nullable=False),
        sa.Column("depot_lat", sa.Double(), nullable=False),
        sa.Column("depot_lng", sa.Double(), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "pickup_routes",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "vehicle_id",
            uuid_t,
            sa.ForeignKey("vehicles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.Text(), nullable=False, server_default="planned"),
        sa.Column("planned_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("solver", sa.Text(), nullable=False),
        sa.Column("solve_ms", sa.Integer(), nullable=False),
        sa.Column("distance_km", sa.Numeric(8, 2), nullable=False),
        sa.Column(
            "stops", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "pickups",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "route_id",
            uuid_t,
            sa.ForeignKey("pickup_routes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "shop_id",
            uuid_t,
            sa.ForeignKey("shops.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("stop_order", sa.Integer(), nullable=False),
        sa.Column("planned_kg", sa.Numeric(8, 3), nullable=False),
        sa.Column("collected_kg", sa.Numeric(8, 3), nullable=True),
        sa.Column(
            "destination_id",
            uuid_t,
            sa.ForeignKey("destinations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("epr_category", enum_map["epr_category"], nullable=True),
        sa.Column("picked_at", ts_t, nullable=True),
        sa.Column("delivered_at", ts_t, nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "share_links",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "company_id",
            uuid_t,
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.Text(), unique=True, nullable=False),
        sa.Column(
            "created_by",
            uuid_t,
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("expires_at", ts_t, nullable=False),
        sa.Column("revoked_at", ts_t, nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "epr_documents",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("lang", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("ingested_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "epr_chunks",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "document_id",
            uuid_t,
            sa.ForeignKey("epr_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("clause_ref", sa.Text(), nullable=False),
        sa.Column("lang", sa.Text(), nullable=False),
        sa.Column("heading", sa.Text(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(384), nullable=True),
        sa.Column(
            "tsv",
            postgresql.TSVECTOR(),
            sa.Computed(
                "to_tsvector('simple', coalesce(heading, '') || ' ' || text)", persisted=True
            ),
            nullable=False,
        ),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index(
        "ix_epr_chunks_embedding_hnsw",
        "epr_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index("ix_epr_chunks_tsv_gin", "epr_chunks", ["tsv"], postgresql_using="gin")

    op.create_table(
        "qa_logs",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column(
            "company_id",
            uuid_t,
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            uuid_t,
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column(
            "citations",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "facts", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("guard_passed", sa.Boolean(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("llm_model", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "llm_cache",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("response", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "agent_runs",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("graph", sa.Text(), nullable=False),
        sa.Column("thread_id", sa.Text(), nullable=False),
        sa.Column("entity_id", uuid_t, nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("started_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("finished_at", ts_t, nullable=True),
        sa.Column("total_ms", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    op.create_table(
        "agent_steps",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "run_id",
            uuid_t,
            sa.ForeignKey("agent_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("node", sa.Text(), nullable=False),
        sa.Column("started_at", ts_t, nullable=False, server_default=now_fn),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("ok", sa.Boolean(), nullable=False),
        sa.Column(
            "summary", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )
    op.create_index("ix_agent_steps_run_id", "agent_steps", ["run_id"])

    op.create_table(
        "model_versions",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column(
            "metrics", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column("artifact_uri", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", ts_t, nullable=False, server_default=now_fn),
    )

    # 5. Read-model views (§6.5)
    op.execute(
        """
        CREATE VIEW v_collector_passport AS
        SELECT
          d.collector_id,
          (d.decided_at AT TIME ZONE 'Asia/Dhaka')::date AS day,
          count(*) AS dropoffs_count,
          sum(d.typed_kg) AS verified_kg,
          coalesce(sum(d.payout_bdt), 0) AS income_bdt
        FROM dropoffs d
        WHERE d.status IN ('approved', 'paid')
          AND d.decided_at IS NOT NULL
        GROUP BY d.collector_id, (d.decided_at AT TIME ZONE 'Asia/Dhaka')::date
        """
    )
    op.execute(
        """
        CREATE VIEW v_shop_daily AS
        SELECT
          d.shop_id,
          (d.decided_at AT TIME ZONE 'Asia/Dhaka')::date AS day,
          count(*) AS dropoffs_count,
          sum(d.typed_kg) AS verified_kg,
          coalesce(sum(d.commission_bdt), 0) AS commission_bdt
        FROM dropoffs d
        WHERE d.status IN ('approved', 'paid')
          AND d.decided_at IS NOT NULL
        GROUP BY d.shop_id, (d.decided_at AT TIME ZONE 'Asia/Dhaka')::date
        """
    )
    op.execute(
        """
        CREATE VIEW v_bin_status AS
        SELECT
          s.id AS shop_id,
          s.code,
          s.name,
          s.thana,
          s.status,
          s.bin_capacity_kg,
          s.bin_current_kg,
          CASE
            WHEN s.bin_capacity_kg > 0
              THEN round((s.bin_current_kg / s.bin_capacity_kg) * 100, 1)
            ELSE 0
          END AS bin_fill_pct
        FROM shops s
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS v_bin_status")
    op.execute("DROP VIEW IF EXISTS v_shop_daily")
    op.execute("DROP VIEW IF EXISTS v_collector_passport")

    op.drop_table("model_versions")
    op.drop_table("agent_steps")
    op.drop_table("agent_runs")
    op.drop_table("llm_cache")
    op.drop_table("qa_logs")
    op.drop_table("epr_chunks")
    op.drop_table("epr_documents")
    op.drop_table("share_links")
    op.drop_table("pickups")
    op.drop_table("pickup_routes")
    op.drop_table("vehicles")
    op.drop_table("destinations")

    op.drop_table("ledger_anchors")
    op.execute("DROP TRIGGER IF EXISTS ledger_no_update_delete ON ledger_entries")
    op.execute("DROP FUNCTION IF EXISTS ledger_append_only()")
    op.drop_table("ledger_entries")
    op.drop_table("outbox")
    op.drop_table("payouts")

    op.drop_table("reviews")
    op.drop_table("integrity_checks")
    op.drop_table("dropoff_shares")
    op.drop_table("detections")
    op.drop_table("dropoff_images")
    op.drop_table("dropoffs")

    op.drop_table("epr_obligations")
    op.drop_table("skus")
    op.drop_table("brands")
    op.drop_table("collectors")
    op.drop_table("shops")
    op.drop_table("otp_challenges")
    op.drop_table("users")
    op.drop_table("companies")

    for enum_name, _ in reversed(_ENUMS):
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
