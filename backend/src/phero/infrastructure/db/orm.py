"""SQLAlchemy 2.0 ORM models for the Phero PostgreSQL 16 + pgvector schema (buildplan §6.3)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    REAL,
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB, TSVECTOR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Citext(UserDefinedType[str]):
    """PostgreSQL case-insensitive text extension type (CITEXT)."""

    cache_ok = True

    def get_col_spec(self, **_kw: Any) -> str:
        return "CITEXT"


class Base(DeclarativeBase):
    """Declarative base for all Phero relational, ledger, vector, and telemetry tables."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# Shared PostgreSQL enum types (created/dropped explicitly in Alembic migrations).
USER_ROLE_ENUM = ENUM("shopkeeper", "brand", "admin", name="user_role", create_type=False)
COMPANY_KIND_ENUM = ENUM(
    "producer", "brand_owner", "importer", "pro", name="company_kind", create_type=False
)
SHOP_STATUS_ENUM = ENUM(
    "pending", "approved", "rejected", "suspended", name="shop_status", create_type=False
)
REWARD_TYPE_ENUM = ENUM("bkash", "discount", name="reward_type", create_type=False)
DROPOFF_STATUS_ENUM = ENUM(
    "received",
    "processing",
    "retake_requested",
    "held",
    "blocked",
    "approved",
    "paid",
    "payout_failed",
    "rejected",
    name="dropoff_status",
    create_type=False,
)
IMAGE_KIND_ENUM = ENUM("mat", "scale", name="image_kind", create_type=False)
BRAND_SOURCE_ENUM = ENUM(
    "classifier", "ocr", "knn", "unknown", name="brand_source", create_type=False
)
CHECK_RESULT_ENUM = ENUM("pass", "warn", "hold", "block", name="check_result", create_type=False)
REVIEW_DECISION_ENUM = ENUM("approve", "reject", name="review_decision", create_type=False)
PAYOUT_PROVIDER_ENUM = ENUM(
    "bkash_sandbox", "simulated", "voucher", name="payout_provider", create_type=False
)
PAYOUT_STATUS_ENUM = ENUM("pending", "sent", "failed", name="payout_status", create_type=False)
OUTBOX_TOPIC_ENUM = ENUM("sms.send", "payout.retry", name="outbox_topic", create_type=False)
OUTBOX_STATUS_ENUM = ENUM(
    "pending", "processing", "done", "failed", name="outbox_status", create_type=False
)
EPR_CATEGORY_ENUM = ENUM(
    "rigid", "flexible", "eps", "single_use", "other", name="epr_category", create_type=False
)
PACK_TYPE_ENUM = ENUM(
    "mono_film", "multilayer", "pet", "rigid_other", "other", name="pack_type", create_type=False
)
DESTINATION_KIND_ENUM = ENUM(
    "recycler", "energy_recovery", name="destination_kind", create_type=False
)
LEDGER_EVENT_ENUM = ENUM(
    "DROPOFF_ACCEPTED",
    "DROPOFF_HELD",
    "DROPOFF_BLOCKED",
    "REVIEW_DECIDED",
    "PAYOUT_SENT",
    "PICKUP_COLLECTED",
    "BATCH_DELIVERED",
    name="ledger_event",
    create_type=False,
)

# ---------------------------------------------------------------------------
# Identity and network
# ---------------------------------------------------------------------------


class CompanyOrm(Base):
    __tablename__ = "companies"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(COMPANY_KIND_ENUM, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class UserOrm(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("phone IS NOT NULL OR email IS NOT NULL", name="phone_or_email_present"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    role: Mapped[str] = mapped_column(USER_ROLE_ENUM, nullable=False)
    phone: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    email: Mapped[str | None] = mapped_column(Citext(), unique=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    company_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class OtpChallengeOrm(Base):
    __tablename__ = "otp_challenges"
    __table_args__ = (
        Index("ix_otp_challenges_phone_created_at", "phone", text("created_at DESC")),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    phone: Mapped[str] = mapped_column(Text, nullable=False)
    code_hash: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ShopOrm(Base):
    __tablename__ = "shops"
    __table_args__ = (Index("ix_shops_status", "status"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    owner_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    owner_name: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str] = mapped_column(Text, nullable=False)
    thana: Mapped[str] = mapped_column(Text, nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[float] = mapped_column(Double, nullable=False)
    lng: Mapped[float] = mapped_column(Double, nullable=False)
    status: Mapped[str] = mapped_column(SHOP_STATUS_ENUM, nullable=False, server_default="pending")
    bin_capacity_kg: Mapped[Decimal] = mapped_column(
        Numeric(8, 3), nullable=False, server_default="50.000"
    )
    bin_current_kg: Mapped[Decimal] = mapped_column(
        Numeric(8, 3), nullable=False, server_default="0.000"
    )
    commission_bdt_per_kg: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), nullable=False, server_default="3.00"
    )
    applied_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CollectorOrm(Base):
    __tablename__ = "collectors"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    phone_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    name: Mapped[str | None] = mapped_column(Text, nullable=True)
    payout_msisdn: Mapped[str | None] = mapped_column(Text, nullable=True)
    reward_pref: Mapped[str] = mapped_column(
        REWARD_TYPE_ENUM, nullable=False, server_default="bkash"
    )
    registered_shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    daily_cap_kg: Mapped[Decimal] = mapped_column(
        Numeric(7, 3), nullable=False, server_default="15.000"
    )
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class BrandOrm(Base):
    __tablename__ = "brands"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name_en: Mapped[str] = mapped_column(Text, nullable=False)
    name_bn: Mapped[str] = mapped_column(Text, nullable=False)
    color: Mapped[str] = mapped_column(Text, nullable=False, server_default="#0F766E")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SkuOrm(Base):
    __tablename__ = "skus"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    brand_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("brands.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    pack_type: Mapped[str] = mapped_column(PACK_TYPE_ENUM, nullable=False)
    epr_category: Mapped[str] = mapped_column(EPR_CATEGORY_ENUM, nullable=False)
    unit_weight_g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    detector_class: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class EprObligationOrm(Base):
    __tablename__ = "epr_obligations"
    __table_args__ = (
        UniqueConstraint(
            "company_id", "epr_year", "category", name="uq_epr_obligations_company_year_cat"
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    epr_year: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(EPR_CATEGORY_ENUM, nullable=False)
    placed_on_market_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    collect_target_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    recycle_target_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


# ---------------------------------------------------------------------------
# Drop-offs and evidence
# ---------------------------------------------------------------------------


class DropoffOrm(Base):
    __tablename__ = "dropoffs"
    __table_args__ = (
        UniqueConstraint("shop_id", "idempotency_key", name="uq_dropoffs_shop_idempotency"),
        CheckConstraint("typed_kg >= 0.05 AND typed_kg <= 50", name="typed_kg_range"),
        Index("ix_dropoffs_shop_received_at", "shop_id", text("received_at DESC")),
        Index("ix_dropoffs_collector_received_at", "collector_id", text("received_at DESC")),
        Index(
            "ix_dropoffs_held_status",
            text("received_at DESC"),
            postgresql_where=text("status = 'held'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    collector_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("collectors.id", ondelete="RESTRICT"), nullable=False
    )
    typed_kg: Mapped[Decimal] = mapped_column(Numeric(7, 3), nullable=False)
    all_items_on_mat: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    reward: Mapped[str] = mapped_column(REWARD_TYPE_ENUM, nullable=False)
    status: Mapped[str] = mapped_column(
        DROPOFF_STATUS_ENUM, nullable=False, server_default="received"
    )
    reasons: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )
    anomaly_score: Mapped[float | None] = mapped_column(REAL, nullable=True)
    expected_kg: Mapped[Decimal | None] = mapped_column(Numeric(7, 3), nullable=True)
    scale_kg: Mapped[Decimal | None] = mapped_column(Numeric(7, 3), nullable=True)
    gps_lat: Mapped[float | None] = mapped_column(Double, nullable=True)
    gps_lng: Mapped[float | None] = mapped_column(Double, nullable=True)
    gps_distance_m: Mapped[float | None] = mapped_column(REAL, nullable=True)
    exif_taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payout_bdt: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    commission_bdt: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    retakes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False)
    agent_thread_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_versions: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    seed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DropoffImageOrm(Base):
    __tablename__ = "dropoff_images"
    __table_args__ = (
        Index("ix_dropoff_images_sha256", "sha256"),
        Index("ix_dropoff_images_dropoff_id", "dropoff_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    dropoff_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("dropoffs.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(IMAGE_KIND_ENUM, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    phash_masked: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blur_score: Mapped[float | None] = mapped_column(REAL, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DetectionOrm(Base):
    __tablename__ = "detections"
    __table_args__ = (Index("ix_detections_image_id", "image_id"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    image_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("dropoff_images.id", ondelete="CASCADE"), nullable=False
    )
    cls: Mapped[str] = mapped_column(Text, nullable=False)
    conf: Mapped[float] = mapped_column(REAL, nullable=False)
    x1: Mapped[float] = mapped_column(REAL, nullable=False)
    y1: Mapped[float] = mapped_column(REAL, nullable=False)
    x2: Mapped[float] = mapped_column(REAL, nullable=False)
    y2: Mapped[float] = mapped_column(REAL, nullable=False)
    brand_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("brands.id", ondelete="SET NULL"), nullable=True
    )
    sku_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("skus.id", ondelete="SET NULL"), nullable=True
    )
    brand_conf: Mapped[float | None] = mapped_column(REAL, nullable=True)
    brand_source: Mapped[str] = mapped_column(
        BRAND_SOURCE_ENUM, nullable=False, server_default="unknown"
    )
    model_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DropoffShareOrm(Base):
    __tablename__ = "dropoff_shares"
    __table_args__ = (
        Index(
            "uq_dropoff_shares_dropoff_brand_cat",
            "dropoff_id",
            text("coalesce(brand_id, '00000000-0000-0000-0000-000000000000'::uuid)"),
            "epr_category",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    dropoff_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("dropoffs.id", ondelete="CASCADE"), nullable=False
    )
    brand_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("brands.id", ondelete="SET NULL"), nullable=True
    )
    sku_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("skus.id", ondelete="SET NULL"), nullable=True
    )
    epr_category: Mapped[str] = mapped_column(EPR_CATEGORY_ENUM, nullable=False)
    items: Mapped[int] = mapped_column(Integer, nullable=False)
    share_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    kg: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class IntegrityCheckOrm(Base):
    __tablename__ = "integrity_checks"
    __table_args__ = (Index("ix_integrity_checks_dropoff_id", "dropoff_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    dropoff_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("dropoffs.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(Text, nullable=False)
    result: Mapped[str] = mapped_column(CHECK_RESULT_ENUM, nullable=False)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    threshold: Mapped[str | None] = mapped_column(Text, nullable=True)
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ReviewOrm(Base):
    __tablename__ = "reviews"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    dropoff_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("dropoffs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    reviewer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decision: Mapped[str] = mapped_column(REVIEW_DECISION_ENUM, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


# ---------------------------------------------------------------------------
# Money, messages, ledger
# ---------------------------------------------------------------------------


class PayoutOrm(Base):
    __tablename__ = "payouts"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    dropoff_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("dropoffs.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(PAYOUT_PROVIDER_ENUM, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    amount_bdt: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    msisdn_masked: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        PAYOUT_STATUS_ENUM, nullable=False, server_default="pending"
    )
    provider_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class OutboxOrm(Base):
    __tablename__ = "outbox"
    __table_args__ = (Index("ix_outbox_status_available_at", "status", "available_at"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    topic: Mapped[str] = mapped_column(OUTBOX_TOPIC_ENUM, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(
        OUTBOX_STATUS_ENUM, nullable=False, server_default="pending"
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class LedgerEntryOrm(Base):
    __tablename__ = "ledger_entries"

    seq: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(LEDGER_EVENT_ENUM, nullable=False)
    entity_type: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    payload_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    image_sha256: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )
    prev_hash: Mapped[str] = mapped_column(Text, nullable=False)
    hash: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class LedgerAnchorOrm(Base):
    __tablename__ = "ledger_anchors"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    last_seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    last_hash: Mapped[str] = mapped_column(Text, nullable=False)
    published_ref: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


# ---------------------------------------------------------------------------
# Logistics, audit, knowledge, telemetry
# ---------------------------------------------------------------------------


class DestinationOrm(Base):
    __tablename__ = "destinations"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(DESTINATION_KIND_ENUM, nullable=False)
    lat: Mapped[float] = mapped_column(Double, nullable=False)
    lng: Mapped[float] = mapped_column(Double, nullable=False)
    accepts: Mapped[list[str]] = mapped_column(ARRAY(PACK_TYPE_ENUM), nullable=False)
    price_bdt_per_kg: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class VehicleOrm(Base):
    __tablename__ = "vehicles"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    capacity_kg: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    depot_lat: Mapped[float] = mapped_column(Double, nullable=False)
    depot_lng: Mapped[float] = mapped_column(Double, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PickupRouteOrm(Base):
    __tablename__ = "pickup_routes"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    vehicle_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("vehicles.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="planned")
    planned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    solver: Mapped[str] = mapped_column(Text, nullable=False)
    solve_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_km: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    stops: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PickupOrm(Base):
    __tablename__ = "pickups"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    route_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("pickup_routes.id", ondelete="CASCADE"), nullable=False
    )
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False
    )
    stop_order: Mapped[int] = mapped_column(Integer, nullable=False)
    planned_kg: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    collected_kg: Mapped[Decimal | None] = mapped_column(Numeric(8, 3), nullable=True)
    destination_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("destinations.id", ondelete="SET NULL"), nullable=True
    )
    epr_category: Mapped[str | None] = mapped_column(EPR_CATEGORY_ENUM, nullable=True)
    picked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ShareLinkOrm(Base):
    __tablename__ = "share_links"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class EprDocumentOrm(Base):
    __tablename__ = "epr_documents"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    lang: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class EprChunkOrm(Base):
    __tablename__ = "epr_chunks"
    __table_args__ = (
        Index(
            "ix_epr_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_epr_chunks_tsv_gin", "tsv", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    document_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("epr_documents.id", ondelete="CASCADE"), nullable=False
    )
    clause_ref: Mapped[str] = mapped_column(Text, nullable=False)
    lang: Mapped[str] = mapped_column(Text, nullable=False)
    heading: Mapped[str | None] = mapped_column(Text, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Any] = mapped_column(Vector(384), nullable=True)
    tsv: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('simple', coalesce(heading, '') || ' ' || text)", persisted=True),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class QaLogOrm(Base):
    __tablename__ = "qa_logs"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    company_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    facts: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    guard_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    llm_model: Mapped[str] = mapped_column(Text, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class LlmCacheOrm(Base):
    __tablename__ = "llm_cache"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AgentRunOrm(Base):
    __tablename__ = "agent_runs"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    graph: Mapped[str] = mapped_column(Text, nullable=False)
    thread_id: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    total_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AgentStepOrm(Base):
    __tablename__ = "agent_steps"
    __table_args__ = (Index("ix_agent_steps_run_id", "run_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    node: Mapped[str] = mapped_column(Text, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ModelVersionOrm(Base):
    __tablename__ = "model_versions"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    artifact_uri: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
