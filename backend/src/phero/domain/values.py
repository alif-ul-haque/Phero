"""Core domain value objects and enums (Decimal-backed, pure Python)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

_KG_QUANT = Decimal("0.001")
_TAKA_QUANT = Decimal("0.01")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_BD_LOCAL_RE = re.compile(r"^01[3-9]\d{8}$")


class UserRole(StrEnum):
    SHOPKEEPER = "shopkeeper"
    BRAND = "brand"
    ADMIN = "admin"


class ShopStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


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


class DestinationKind(StrEnum):
    RECYCLER = "recycler"
    ENERGY_RECOVERY = "energy_recovery"


class RewardType(StrEnum):
    BKASH = "bkash"
    DISCOUNT = "discount"


class PayoutProviderKind(StrEnum):
    BKASH_SANDBOX = "bkash_sandbox"
    SIMULATED = "simulated"
    VOUCHER = "voucher"


class PayoutStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class LedgerEventType(StrEnum):
    DROPOFF_ACCEPTED = "DROPOFF_ACCEPTED"
    DROPOFF_HELD = "DROPOFF_HELD"
    DROPOFF_BLOCKED = "DROPOFF_BLOCKED"
    REVIEW_DECIDED = "REVIEW_DECIDED"
    PAYOUT_SENT = "PAYOUT_SENT"
    PICKUP_COLLECTED = "PICKUP_COLLECTED"
    BATCH_DELIVERED = "BATCH_DELIVERED"


class OutboxTopic(StrEnum):
    SMS_SEND = "sms.send"
    PAYOUT_RETRY = "payout.retry"


class OutboxStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Kg:
    """Weight in kilograms stored as a non-negative Decimal with 3 decimal places."""

    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            raise TypeError("Kg requires a Decimal value, never float")
        if self.value < Decimal("0"):
            raise ValueError("Kg cannot be negative")
        object.__setattr__(self, "value", self.value.quantize(_KG_QUANT, rounding=ROUND_HALF_UP))

    def __str__(self) -> str:
        return f"{self.value:.3f}"


@dataclass(frozen=True, slots=True)
class Taka:
    """Bangladeshi Taka amount stored as a non-negative Decimal with 2 decimal places."""

    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.value, Decimal):
            raise TypeError("Taka requires a Decimal value, never float")
        if self.value < Decimal("0"):
            raise ValueError("Taka cannot be negative")
        object.__setattr__(self, "value", self.value.quantize(_TAKA_QUANT, rounding=ROUND_HALF_UP))

    def __str__(self) -> str:
        return f"{self.value:.2f}"


@dataclass(frozen=True, slots=True)
class Phone:
    """Bangladesh mobile number normalized to +8801XXXXXXXXX with masked display helper."""

    e164: str

    def __post_init__(self) -> None:
        digits = re.sub(r"[\s\-()+]", "", self.e164)
        if digits.startswith("880") and len(digits) == 13:
            local = f"0{digits[3:]}"
        elif digits.startswith("0") and len(digits) == 11:
            local = digits
        else:
            raise ValueError("Invalid Bangladesh mobile phone number")
        if not _BD_LOCAL_RE.match(local):
            raise ValueError("Invalid Bangladesh mobile phone number")
        object.__setattr__(self, "e164", f"+88{local}")

    @property
    def local(self) -> str:
        """Return 11-digit local format, e.g. 01712344521."""
        return self.e164[3:]

    @property
    def masked(self) -> str:
        """Return PII-safe masked format, e.g. 01712-••4521 (NFR-PRIV-03)."""
        local = self.local
        return f"{local[:5]}-••{local[-4:]}"

    def __str__(self) -> str:
        return self.e164


@dataclass(frozen=True, slots=True)
class GeoPoint:
    """WGS-84 latitude and longitude coordinates."""

    lat: float
    lng: float

    def __post_init__(self) -> None:
        if not (-90.0 <= self.lat <= 90.0):
            raise ValueError("Latitude must be between -90 and 90")
        if not (-180.0 <= self.lng <= 180.0):
            raise ValueError("Longitude must be between -180 and 180")


@dataclass(frozen=True, slots=True)
class Sha256:
    """64-character lowercase hexadecimal SHA-256 digest."""

    hexdigest: str

    def __post_init__(self) -> None:
        normalized = self.hexdigest.lower()
        if not _SHA256_RE.match(normalized):
            raise ValueError("Sha256 must be a 64-character hex digest")
        object.__setattr__(self, "hexdigest", normalized)

    def __str__(self) -> str:
        return self.hexdigest
