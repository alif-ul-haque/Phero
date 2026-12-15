"""Deterministic OpenAPI v0 stub fixtures shared across v1 stub routers."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from phero.presentation.schemas.brand import CategoryProgress
from phero.presentation.schemas.common import (
    BrandSource,
    CheckResult,
    DetectorClass,
    DropoffStatus,
    EprCategory,
    ImageKind,
    LedgerEventType,
    PayoutProvider,
    PayoutStatus,
    ReasonCode,
    RewardType,
    ShopStatus,
)
from phero.presentation.schemas.dropoffs import (
    BrandShareItem,
    DecisionInfo,
    DetectionItem,
    DropoffCollectorRef,
    DropoffDetailResponse,
    DropoffImageItem,
    DropoffShopRef,
    DropoffSummary,
    IntegrityCheckItem,
    LedgerRefItem,
    PayoutInfo,
)
from phero.presentation.schemas.shops import CollectorResponse, ShopResponse

STUB_NOW = datetime(2026, 12, 14, 5, 46, 10, tzinfo=UTC)
STUB_SHOP_ID = UUID("00000000-0000-4000-8000-000000000014")
STUB_COLLECTOR_ID = UUID("00000000-0000-4000-8000-000000000217")
STUB_COMPANY_ID = UUID("00000000-0000-4000-8000-000000000101")
STUB_USER_ID = UUID("00000000-0000-4000-8000-000000000001")
STUB_DROPOFF_ID = UUID("7d0c5c1e-0000-4000-8000-000000001043")
STUB_HELD_DROPOFF_ID = UUID("7d0c5c1e-0000-4000-8000-000000001044")
STUB_SHARE_LINK_ID = UUID("00000000-0000-4000-8000-000000009001")
STUB_SKU_ID = UUID("00000000-0000-4000-8000-000000005001")

STUB_PREV_HASH = "a195" + "0" * 60
STUB_HASH = "10d3" + "0" * 60
STUB_IMAGE_SHA256 = "e3b0" + "0" * 60


def sample_shop(*, status: ShopStatus = ShopStatus.APPROVED) -> ShopResponse:
    return ShopResponse(
        id=STUB_SHOP_ID,
        code="S-014",
        name="Jamal Store",
        owner_name="Md. Jamal Uddin",
        phone="01711001122",
        thana="Mirpur",
        address="Section 10, Road 4, Mirpur, Dhaka",
        lat=23.8069,
        lng=90.3687,
        status=status,
        bin_capacity_kg=Decimal("50.000"),
        bin_current_kg=Decimal("31.400"),
        bin_fill_pct=Decimal("62.8"),
        commission_bdt_per_kg=Decimal("3.00"),
        applied_at=STUB_NOW,
        approved_at=STUB_NOW if status == ShopStatus.APPROVED else None,
    )


def sample_collector() -> CollectorResponse:
    return CollectorResponse(
        id=STUB_COLLECTOR_ID,
        code="P-0217",
        phone="01712344521",
        msisdn_masked="01712-••4521",
        name="Rokeya",
        payout_msisdn="01712344521",
        reward_pref=RewardType.BKASH,
        registered_shop_id=STUB_SHOP_ID,
        daily_cap_kg=Decimal("15.000"),
        consent_at=STUB_NOW,
        created_at=STUB_NOW,
    )


def sample_dropoff_detail(
    dropoff_id: UUID = STUB_DROPOFF_ID,
    *,
    held: bool = False,
) -> DropoffDetailResponse:
    status = DropoffStatus.HELD if held else DropoffStatus.PAID
    reasons = [ReasonCode.OVER_DAILY_CAP] if held else []
    return DropoffDetailResponse(
        id=dropoff_id,
        code="D-1044" if held else "D-1043",
        status=status,
        typed_kg=Decimal("2.800"),
        reward=RewardType.BKASH,
        all_items_on_mat=False,
        retakes=0,
        gps_lat=23.8069,
        gps_lng=90.3687,
        gps_distance_m=14.2,
        shop=DropoffShopRef(id=STUB_SHOP_ID, code="S-014", name="Jamal Store"),
        collector=DropoffCollectorRef(
            id=STUB_COLLECTOR_ID,
            code="P-0217",
            name="Rokeya",
            msisdn_masked="01712-••4521",
        ),
        images=[
            DropoffImageItem(
                kind=ImageKind.MAT,
                attempt=0,
                url="https://storage.phero.local/presigned/mat-demo.jpg",
                sha256=STUB_IMAGE_SHA256,
            ),
            DropoffImageItem(
                kind=ImageKind.SCALE,
                attempt=0,
                url="https://storage.phero.local/presigned/scale-demo.jpg",
                sha256=STUB_IMAGE_SHA256,
            ),
        ],
        detections=[
            DetectionItem(
                cls=DetectorClass.SACHET_PACKET,
                conf=0.94,
                box=(0.12, 0.18, 0.19, 0.31),
                brand="sunsilk",
                brand_conf=0.93,
                brand_source=BrandSource.CLASSIFIER,
            ),
        ],
        shares=[
            BrandShareItem(
                brand="sunsilk",
                epr_category=EprCategory.FLEXIBLE,
                items=5,
                share_pct=Decimal("11.0"),
                kg=Decimal("0.308"),
            ),
            BrandShareItem(
                brand=None,
                epr_category=EprCategory.FLEXIBLE,
                items=2,
                share_pct=Decimal("4.5"),
                kg=Decimal("0.126"),
            ),
        ],
        checks=[
            IntegrityCheckItem(
                code=ReasonCode.DUP_NEAR,
                result=CheckResult.PASS,
                value=29,
                threshold=6,
            ),
            IntegrityCheckItem(
                code=ReasonCode.OVER_DAILY_CAP,
                result=CheckResult.HOLD if held else CheckResult.PASS,
                value="16.400" if held else "2.800",
                threshold="15.000",
            ),
        ],
        decision=DecisionInfo(status=status, reasons=reasons, decided_at=STUB_NOW),
        payout=(
            None
            if held
            else PayoutInfo(
                provider=PayoutProvider.SIMULATED,
                amount_bdt=Decimal("34.00"),
                ref="SIM-8F3A21",
                status=PayoutStatus.SENT,
                simulated=True,
            )
        ),
        commission_bdt=None if held else Decimal("8.40"),
        ledger=[
            LedgerRefItem(
                seq=24881,
                event=LedgerEventType.DROPOFF_HELD if held else LedgerEventType.DROPOFF_ACCEPTED,
                prev_hash=STUB_PREV_HASH,
                hash=STUB_HASH,
            ),
        ],
        model_versions={"detector": "stub-v0", "brand": "stub-v0"},
        received_at=STUB_NOW,
    )


def sample_dropoff_summary(dropoff_id: UUID = STUB_DROPOFF_ID) -> DropoffSummary:
    return DropoffSummary(
        id=dropoff_id,
        code="D-1043",
        status=DropoffStatus.PAID,
        typed_kg=Decimal("2.800"),
        reward=RewardType.BKASH,
        payout_bdt=Decimal("34.00"),
        commission_bdt=Decimal("8.40"),
        reasons=[],
        shop=DropoffShopRef(id=STUB_SHOP_ID, code="S-014", name="Jamal Store"),
        collector=DropoffCollectorRef(
            id=STUB_COLLECTOR_ID,
            code="P-0217",
            name="Rokeya",
            msisdn_masked="01712-••4521",
        ),
        received_at=STUB_NOW,
        decided_at=STUB_NOW,
    )


def sample_five_epr_categories() -> list[CategoryProgress]:
    return [
        CategoryProgress(
            category=EprCategory.RIGID,
            placed_on_market_kg=Decimal("10000.000"),
            collect_target_pct=Decimal("15.0"),
            recycle_target_pct=Decimal("7.5"),
            target_kg=Decimal("1500.000"),
            collected_kg=Decimal("412.500"),
            progress_pct=Decimal("27.5"),
        ),
        CategoryProgress(
            category=EprCategory.FLEXIBLE,
            placed_on_market_kg=Decimal("20000.000"),
            collect_target_pct=Decimal("15.0"),
            recycle_target_pct=Decimal("7.5"),
            target_kg=Decimal("3000.000"),
            collected_kg=Decimal("945.200"),
            progress_pct=Decimal("31.5"),
        ),
        CategoryProgress(
            category=EprCategory.EPS,
            placed_on_market_kg=Decimal("500.000"),
            collect_target_pct=Decimal("15.0"),
            recycle_target_pct=Decimal("7.5"),
            target_kg=Decimal("75.000"),
            collected_kg=Decimal("0.000"),
            progress_pct=Decimal("0.0"),
        ),
        CategoryProgress(
            category=EprCategory.SINGLE_USE,
            placed_on_market_kg=Decimal("1000.000"),
            collect_target_pct=Decimal("15.0"),
            recycle_target_pct=Decimal("7.5"),
            target_kg=Decimal("150.000"),
            collected_kg=Decimal("38.000"),
            progress_pct=Decimal("25.3"),
        ),
        CategoryProgress(
            category=EprCategory.OTHER,
            placed_on_market_kg=Decimal("500.000"),
            collect_target_pct=Decimal("15.0"),
            recycle_target_pct=Decimal("7.5"),
            target_kg=Decimal("75.000"),
            collected_kg=Decimal("0.000"),
            progress_pct=Decimal("0.0"),
        ),
    ]
