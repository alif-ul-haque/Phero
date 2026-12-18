"""Shop, collector, company, and brand-user schemas (FR-SHOP)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from phero.presentation.schemas.common import (
    CompanyKind,
    DecimalStr,
    DestinationKind,
    EprCategory,
    PackType,
    ReviewDecision,
    RewardType,
    ShopStatus,
)


class ShopCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120, examples=["Jamal Store"])
    owner_name: str = Field(min_length=2, max_length=120, examples=["Md. Jamal Uddin"])
    phone: str = Field(min_length=10, max_length=20, examples=["01711001122"])
    thana: str = Field(min_length=2, max_length=80, examples=["Mirpur"])
    address: str = Field(min_length=4, max_length=240, examples=["Section 10, Road 4, Mirpur"])
    lat: float = Field(ge=-90.0, le=90.0, examples=[23.8069])
    lng: float = Field(ge=-180.0, le=180.0, examples=[90.3687])


class ShopResponse(BaseModel):
    id: UUID
    code: str = Field(examples=["S-014"])
    name: str
    owner_name: str
    phone: str
    thana: str
    address: str
    lat: float
    lng: float
    status: ShopStatus
    bin_capacity_kg: DecimalStr
    bin_current_kg: DecimalStr
    bin_fill_pct: DecimalStr
    commission_bdt_per_kg: DecimalStr
    applied_at: datetime
    approved_at: datetime | None = None


class ShopListResponse(BaseModel):
    items: list[ShopResponse]
    next_cursor: str | None = None


class ShopDecisionRequest(BaseModel):
    decision: ReviewDecision
    note: str = Field(default="", max_length=500)


class ShopDecisionResponse(BaseModel):
    id: UUID
    code: str
    status: ShopStatus
    decided_at: datetime


class CollectorCreateRequest(BaseModel):
    phone: str = Field(min_length=10, max_length=20, examples=["01712344521"])
    name: str = Field(min_length=1, max_length=120, examples=["Rokeya"])
    payout_msisdn: str = Field(min_length=10, max_length=20, examples=["01712344521"])
    reward_pref: RewardType = RewardType.BKASH
    consent_granted: bool = True


class CollectorResponse(BaseModel):
    id: UUID
    code: str = Field(examples=["P-0217"])
    phone: str
    msisdn_masked: str = Field(examples=["01712-••4521"])
    name: str
    payout_msisdn: str
    reward_pref: RewardType
    registered_shop_id: UUID
    daily_cap_kg: DecimalStr
    consent_at: datetime | None = None
    created_at: datetime


class CollectorListResponse(BaseModel):
    items: list[CollectorResponse]


class CompanyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160, examples=["Dhaka Circular PRO (Demo)"])
    kind: CompanyKind = CompanyKind.PRO


class CompanyResponse(BaseModel):
    id: UUID
    name: str
    kind: CompanyKind
    created_at: datetime


class BrandUserCreateRequest(BaseModel):
    company_id: UUID
    email: str = Field(min_length=3, max_length=254, examples=["compliance@demo-pro.example"])
    display_name: str = Field(min_length=2, max_length=120, examples=["Nadia Rahman"])
    password: str = Field(min_length=8, max_length=128)


class BrandUserResponse(BaseModel):
    id: UUID
    company_id: UUID
    email: str
    display_name: str
    created_at: datetime


class PassportDailyItem(BaseModel):
    day: date
    dropoffs_count: int = Field(ge=0)
    verified_kg: DecimalStr
    income_bdt: DecimalStr


class PassportShopItem(BaseModel):
    shop_id: UUID
    shop_code: str = Field(examples=["S-014"])
    shop_name: str
    thana: str
    dropoffs_count: int = Field(ge=0)
    verified_kg: DecimalStr


class PickerPassportResponse(BaseModel):
    collector_id: UUID
    collector_code: str = Field(examples=["P-0217"])
    collector_name: str
    msisdn_masked: str = Field(examples=["01712-••4521"])
    first_seen_at: datetime
    days: int = Field(examples=[30])
    can_share: bool
    consent_at: datetime | None = None
    total_dropoffs: int = Field(ge=0)
    total_verified_kg: DecimalStr
    total_income_bdt: DecimalStr
    daily: list[PassportDailyItem]
    shops_used: list[PassportShopItem]
    generated_at: datetime


class ShareablePickerPassportResponse(PickerPassportResponse):
    ledger_ok: bool
    latest_seq: int = Field(ge=0)
    latest_hash: str


class BinForecastItem(BaseModel):
    shop_id: UUID
    shop_code: str = Field(examples=["S-014"])
    shop_name: str
    thana: str
    lat: float
    lng: float
    bin_capacity_kg: DecimalStr
    bin_current_kg: DecimalStr
    fill_pct: DecimalStr
    ewma_daily_kg: DecimalStr
    projected_24h_kg: DecimalStr
    projected_24h_fill_pct: DecimalStr
    hours_to_threshold: DecimalStr | None = None
    due_for_pickup: bool


class BinForecastListResponse(BaseModel):
    total_shops: int = Field(ge=0)
    due_count: int = Field(ge=0)
    items: list[BinForecastItem]
    generated_at: datetime


class RoutePlanRequest(BaseModel):
    vehicle_id: UUID | None = None
    shop_ids: list[UUID] | None = None


class StreamDestinationItem(BaseModel):
    pack_type: PackType
    destination_id: UUID
    destination_name: str
    destination_kind: DestinationKind
    distance_km: DecimalStr
    price_bdt_per_kg: DecimalStr


class PickupStopItem(BaseModel):
    id: UUID
    route_id: UUID
    shop_id: UUID
    shop_code: str
    shop_name: str
    thana: str
    lat: float
    lng: float
    stop_order: int = Field(ge=1)
    planned_kg: DecimalStr
    collected_kg: DecimalStr | None = None
    destination_id: UUID | None = None
    epr_category: EprCategory | None = None
    picked_at: datetime | None = None
    delivered_at: datetime | None = None


class PickupRouteResponse(BaseModel):
    id: UUID
    vehicle_id: UUID
    vehicle_name: str
    status: str
    planned_at: datetime
    solver: str
    solve_ms: int = Field(ge=0)
    distance_km: DecimalStr
    stream_destinations: list[StreamDestinationItem]
    pickups: list[PickupStopItem]


class PickupRouteListResponse(BaseModel):
    items: list[PickupRouteResponse]


class PickupCollectRequest(BaseModel):
    collected_kg: Decimal = Field(gt=Decimal("0"), le=Decimal("1000"))


class PickupDeliverRequest(BaseModel):
    destination_id: UUID
    epr_category: EprCategory


class PickupCustodyResponse(BaseModel):
    pickup: PickupStopItem
    ledger_seq: int = Field(ge=1)
    ledger_hash: str
    route_completed: bool
