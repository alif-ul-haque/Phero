"""Shared OpenAPI v0 Pydantic types, enums, and RFC 9457 error schemas."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, Field, PlainSerializer, WithJsonSchema

DecimalStr = Annotated[
    Decimal,
    PlainSerializer(str, return_type=str, when_used="json"),
    WithJsonSchema({"type": "string", "examples": ["2.800"]}),
]


class UserRole(StrEnum):
    SHOPKEEPER = "shopkeeper"
    BRAND = "brand"
    ADMIN = "admin"


class ShopStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class RewardType(StrEnum):
    BKASH = "bkash"
    DISCOUNT = "discount"


class CompanyKind(StrEnum):
    PRODUCER = "producer"
    BRAND_OWNER = "brand_owner"
    IMPORTER = "importer"
    PRO = "pro"


class DropoffStatus(StrEnum):
    RECEIVED = "received"
    PROCESSING = "processing"
    RETAKE_REQUESTED = "retake_requested"
    HELD = "held"
    BLOCKED = "blocked"
    APPROVED = "approved"
    PAID = "paid"
    PAYOUT_FAILED = "payout_failed"
    REJECTED = "rejected"


class ImageKind(StrEnum):
    MAT = "mat"
    SCALE = "scale"


class DetectorClass(StrEnum):
    SACHET_PACKET = "sachet_packet"
    POLYTHENE_FILM = "polythene_film"
    PET_BOTTLE = "pet_bottle"
    CUP_CONTAINER = "cup_container"
    STRAW_CUTLERY = "straw_cutlery"
    OTHER_HARD = "other_hard"


class BrandSource(StrEnum):
    CLASSIFIER = "classifier"
    OCR = "ocr"
    KNN = "knn"
    UNKNOWN = "unknown"


class EprCategory(StrEnum):
    RIGID = "rigid"
    FLEXIBLE = "flexible"
    EPS = "eps"
    SINGLE_USE = "single_use"
    OTHER = "other"


class PackType(StrEnum):
    MONO_FILM = "mono_film"
    MULTILAYER = "multilayer"
    PET = "pet"
    RIGID_OTHER = "rigid_other"
    OTHER = "other"


class CheckResult(StrEnum):
    PASS = "pass"
    WARN = "warn"
    HOLD = "hold"
    BLOCK = "block"


class ReviewDecision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class PayoutProvider(StrEnum):
    BKASH_SANDBOX = "bkash_sandbox"
    SIMULATED = "simulated"
    VOUCHER = "voucher"


class PayoutStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class DestinationKind(StrEnum):
    RECYCLER = "recycler"
    ENERGY_RECOVERY = "energy_recovery"


class LedgerEventType(StrEnum):
    DROPOFF_ACCEPTED = "DROPOFF_ACCEPTED"
    DROPOFF_HELD = "DROPOFF_HELD"
    DROPOFF_BLOCKED = "DROPOFF_BLOCKED"
    REVIEW_DECIDED = "REVIEW_DECIDED"
    PAYOUT_SENT = "PAYOUT_SENT"
    PICKUP_COLLECTED = "PICKUP_COLLECTED"
    BATCH_DELIVERED = "BATCH_DELIVERED"


class ReasonCode(StrEnum):
    QUALITY_BLUR = "QUALITY_BLUR"
    QUALITY_DARK = "QUALITY_DARK"
    QUALITY_NO_MAT = "QUALITY_NO_MAT"
    QUALITY_TOO_FEW_ITEMS = "QUALITY_TOO_FEW_ITEMS"
    RETAKES_EXHAUSTED = "RETAKES_EXHAUSTED"
    DUP_EXACT = "DUP_EXACT"
    DUP_NEAR = "DUP_NEAR"
    SIMILAR_PHOTO = "SIMILAR_PHOTO"
    GPS_FAR = "GPS_FAR"
    GPS_MISSING = "GPS_MISSING"
    OVER_DAILY_CAP = "OVER_DAILY_CAP"
    WEIGHT_IMPLAUSIBLE = "WEIGHT_IMPLAUSIBLE"
    SCALE_MISMATCH = "SCALE_MISMATCH"
    SCALE_UNREADABLE = "SCALE_UNREADABLE"
    VELOCITY_COLLECTOR = "VELOCITY_COLLECTOR"
    VELOCITY_SHOP = "VELOCITY_SHOP"
    EXIF_TIME_SKEW = "EXIF_TIME_SKEW"
    EXIF_MISSING = "EXIF_MISSING"
    ANOMALY_HIGH = "ANOMALY_HIGH"
    UNKNOWN_SHARE_HIGH = "UNKNOWN_SHARE_HIGH"
    MODEL_ERROR = "MODEL_ERROR"
    CHECK_ERROR = "CHECK_ERROR"


class FieldValidationError(BaseModel):
    loc: list[str]
    msg: str
    type: str


class ProblemDetail(BaseModel):
    """RFC 9457 application/problem+json error envelope."""

    type: str = Field(examples=["/problems/shop-not-approved"])
    title: str = Field(examples=["Shop not approved"])
    status: int = Field(examples=[403])
    detail: str = Field(examples=["Shop S-031 is waiting for approval."])
    code: str = Field(examples=["SHOP_NOT_APPROVED"])
    errors: list[FieldValidationError] | None = None


PROBLEM_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {
        "model": ProblemDetail,
        "content": {"application/problem+json": {}},
        "description": "Authentication required or invalid token",
    },
    403: {
        "model": ProblemDetail,
        "content": {"application/problem+json": {}},
        "description": "Forbidden (wrong role or shop not approved)",
    },
    404: {
        "model": ProblemDetail,
        "content": {"application/problem+json": {}},
        "description": "Resource not found or belongs to another tenant",
    },
    409: {
        "model": ProblemDetail,
        "content": {"application/problem+json": {}},
        "description": "State conflict",
    },
    422: {
        "model": ProblemDetail,
        "content": {"application/problem+json": {}},
        "description": "Validation error",
    },
}
