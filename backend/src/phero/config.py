"""Application settings loaded from environment variables (buildplan Appendix A, SRS §7)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration; all money/weight/ratio thresholds use Decimal."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment and HTTP
    app_env: Literal["dev", "prod", "offline", "test"] = "dev"
    log_level: str = "INFO"
    cors_origins: str = "https://phero-rho.vercel.app,http://localhost:5173"

    # Database
    database_url: str = "postgresql+asyncpg://phero_app:phero@localhost:5432/phero"

    # Auth
    jwt_secret: str = "dev-only-insecure-secret-change-me-32-bytes"
    jwt_ttl_min: int = Field(default=60, ge=1)

    # Object storage (MinIO / S3)
    s3_endpoint: str = "http://localhost:9000"
    s3_bucket: str = "phero-photos"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"

    # ML runtime
    models_dir: str = "/models"
    model_manifest: str = "ml/models/manifest.json"
    ort_num_threads: int = Field(default=2, ge=1)

    # LLM and embeddings
    llm_provider: Literal["gemini", "ollama", "cache"] = "cache"
    llm_model: str = "gemini-3.8-live"
    # Other Gemini models for when the first does not answer, with commas between them
    llm_model_backup: str = "gemini-3.1-flash-lite,gemini-3.5-flash-lite"
    gemini_api_key: str = ""
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    # Languages the local model may write to brands. Its Bangla turned rules around (E6), so Bangla
    # questions get the clauses word for word.
    ollama_writes: list[Literal["bn", "en"]] = ["en"]
    embedding_model: str = "multilingual-e5-small"
    detector_model: str = "detector"
    brand_model: str = "brand"
    ocr_model: str = "brand-ocr"
    brand_lexicon_file: str = "../data/brands/lexicon.csv"
    llm_timeout_s: float = Field(default=20.0, gt=0)
    epr_clauses_file: str = "../data/epr/clauses.jsonl"
    # After this many seconds the assistant answers without the LLM
    qa_budget_s: float = Field(default=40.0, gt=0)
    qa_questions_per_min: int = Field(default=10, ge=1)
    # Limits against guessing and flooding (NFR-SEC-03)
    otp_per_min: int = Field(default=3, ge=1)  # per phone number
    logins_per_min: int = Field(default=10, ge=1)  # per internet address
    uploads_per_min: int = Field(default=30, ge=1)  # per shop
    report_llm_budget_s: float = Field(default=15.0, gt=0)

    # Payout adapter
    payout_provider: Literal["bkash_sandbox", "simulated"] = "simulated"
    bkash_base_url: str = ""
    bkash_app_key: str = ""
    bkash_app_secret: str = ""
    bkash_username: str = ""
    bkash_password: str = ""

    # SMS adapter
    sms_provider: Literal["twilio", "console"] = "console"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from: str = ""

    # Business rules (SRS §7) — Decimal for money, weight, ratios, tolerances
    payout_tk_per_kg: Decimal = Decimal("12")
    commission_tk_per_kg: Decimal = Decimal("3")
    daily_cap_kg: Decimal = Decimal("15")
    gps_radius_m: int = Field(default=100, ge=1)
    scale_tolerance: Decimal = Decimal("0.05")
    # PROVISIONAL: set on drawn displays, not on photos of real scales (ML-07)
    scale_conf_min: Decimal = Field(default=Decimal("0.95"), gt=0, lt=1)
    plausibility_min: Decimal = Decimal("0.6")
    plausibility_max: Decimal = Decimal("1.8")
    full_batch_max_kg: Decimal = Decimal("1.5")
    unknown_share_warn: Decimal = Decimal("0.60")
    # PROVISIONAL: set on generated images, not on real shop photos yet
    quality_sharpness_min: float = Field(default=60.0, ge=0)
    quality_brightness_min: float = Field(default=45.0, ge=0, le=255)
    # Ask for a new photo when the mat is not found. Off until tried with the printed mat
    mat_required: bool = False
    # PROVISIONAL: with less of the mat covered, two honest photos can look the same
    mat_min_covered: float = Field(default=0.05, ge=0, le=1)
    phash_block_max: int = Field(default=6, ge=0)
    phash_hold_max: int = Field(default=12, ge=0)
    anomaly_hold: Decimal = Decimal("0.70")
    max_retakes: int = Field(default=2, ge=0)
    det_conf_min: Decimal = Field(default=Decimal("0.25"), gt=0, lt=1)
    brand_conf_min: Decimal = Decimal("0.70")
    # Reading brand names from packs (ML-05). "Kurmure" and "Kurkure" are 0.86 alike.
    ocr_match_min: Decimal = Field(default=Decimal("0.90"), gt=0, le=1)
    ocr_conf_min: Decimal = Field(default=Decimal("0.70"), gt=0, lt=1)
    ocr_budget_s: float = Field(default=3.0, gt=0)
    velocity_collector_day: int = Field(default=5, ge=1)
    velocity_shop_hour: int = Field(default=20, ge=1)
    exif_max_skew_min: int = Field(default=15, ge=1)
    share_link_max_days: int = Field(default=30, ge=1)
    epr_year_start: date = date(2026, 8, 13)

    # Optional observability
    sentry_dsn: str = ""
    langsmith_api_key: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        """Return non-empty CORS origins parsed from comma-separated string."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def _validate_production_secrets(self) -> Settings:
        if self.app_env == "prod" and (
            len(self.jwt_secret.encode("utf-8")) < 32 or self.jwt_secret.startswith("dev-only-")
        ):
            raise ValueError("JWT_SECRET must be a random secret of at least 32 bytes in prod")
        return self

    @property
    def gemini_models(self) -> list[str]:
        """The Gemini models in the order in which they are asked."""
        names = [self.llm_model, *self.llm_model_backup.split(",")]
        return list(dict.fromkeys(name.strip() for name in names if name.strip()))

    @property
    def llm_writes(self) -> list[Literal["bn", "en"]]:
        """Languages in which the chosen language model may write answers."""
        return self.ollama_writes if self.llm_provider == "ollama" else ["bn", "en"]
