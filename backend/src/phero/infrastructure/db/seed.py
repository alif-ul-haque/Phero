"""Idempotent demo database seed (buildplan §6.6): `python -m phero.infrastructure.db.seed`."""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID, uuid5

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from phero.config import Settings
from phero.domain.model.ledger import LedgerEvent
from phero.domain.values import LedgerEventType
from phero.infrastructure.auth.argon2_hasher import Argon2PasswordHasher
from phero.infrastructure.db.orm import (
    BrandOrm,
    CollectorOrm,
    CompanyOrm,
    DestinationOrm,
    DropoffOrm,
    DropoffShareOrm,
    EprObligationOrm,
    LedgerEntryOrm,
    ShopOrm,
    SkuOrm,
    UserOrm,
    VehicleOrm,
)
from phero.infrastructure.db.repositories.ledger import SqlAlchemyLedgerRepository
from phero.infrastructure.db.session import create_engine, create_session_factory

SEED_NAMESPACE = UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
_BASE_TIME = datetime(2026, 12, 12, 6, 0, 0, tzinfo=UTC)
_PAYOUT_PER_KG = Decimal("12")
_COMMISSION_PER_KG = Decimal("3")
# The brands that the brand model can name (ML-04). "pran" is in the first list as a bottle.
# PROVISIONAL weight: the typical sachet of ml/configs/labelmap.yaml, not weighed yet (DATA-01).
_SNACK_WEIGHT_G = Decimal("3.00")
_SNACK_BRANDS = (
    ("bombay_sweets", "Bombay Sweets", "বোম্বে সুইটস", "#15803D"),
    ("detos", "Detos", "ডেটোস", "#B91C1C"),
    ("kurkure", "Kurkure", "কুরকুরে", "#C2410C"),
    ("kurmure", "Kurmure", "কুড়মুড়ে", "#A21CAF"),
    ("lays", "Lay's", "লেইস", "#CA8A04"),
    ("olympic", "Olympic", "অলিম্পিক", "#1E40AF"),
    ("ruchi", "Ruchi", "রুচি", "#4D7C0F"),
)


def _seed_uuid(key: str) -> UUID:
    return uuid5(SEED_NAMESPACE, f"phero-seed:{key}")


@dataclass(frozen=True, slots=True)
class SeedPlan:
    """Pure in-memory representation of the deterministic demo seed dataset."""

    companies: list[dict[str, Any]]
    users: list[dict[str, Any]]
    brands: list[dict[str, Any]]
    skus: list[dict[str, Any]]
    obligations: list[dict[str, Any]]
    shops: list[dict[str, Any]]
    collectors: list[dict[str, Any]]
    destinations: list[dict[str, Any]]
    vehicles: list[dict[str, Any]]
    dropoffs: list[dict[str, Any]]
    dropoff_shares: list[dict[str, Any]]


def build_seed_plan(*, historical_dropoffs: int = 5000) -> SeedPlan:
    """Build deterministic demo rows matching buildplan §6.6 (10 shops, 50 collectors, etc.)."""
    company_id = _seed_uuid("company:demo-pro")
    admin_id = _seed_uuid("user:admin")
    brand_user_id = _seed_uuid("user:brand")
    shop_owner_id = _seed_uuid("user:shop-014")

    companies = [
        {
            "id": company_id,
            "name": "Dhaka Circular PRO (Demo)",
            "kind": "pro",
            "created_at": _BASE_TIME,
        }
    ]
    hasher = Argon2PasswordHasher()
    users = [
        {
            "id": admin_id,
            "role": "admin",
            "phone": None,
            "email": "admin@phero.example",
            "password_hash": hasher.hash("phero-admin"),
            "display_name": "Phero operations",
            "company_id": None,
            "status": "active",
            "created_at": _BASE_TIME,
        },
        {
            "id": brand_user_id,
            "role": "brand",
            "phone": None,
            "email": "brand@shonali.example",
            "password_hash": hasher.hash("shonali2026"),
            "display_name": "Nusrat Jahan",
            "company_id": company_id,
            "status": "active",
            "created_at": _BASE_TIME,
        },
        {
            "id": shop_owner_id,
            "role": "shopkeeper",
            "phone": "+8801711000014",
            "email": None,
            "password_hash": None,
            "display_name": "Md. Jamal Uddin",
            "company_id": None,
            "status": "active",
            "created_at": _BASE_TIME,
        },
    ]

    brand_specs = [
        (
            "sunsilk",
            "Sunsilk",
            "সানসিল্ক",
            "#0F766E",
            "multilayer",
            "flexible",
            "2.30",
            "sachet_packet",
        ),
        (
            "lux",
            "Lux",
            "লাক্স",
            "#BE185D",
            "multilayer",
            "flexible",
            "2.10",
            "sachet_packet",
        ),
        (
            "rin",
            "Rin",
            "রিন",
            "#1D4ED8",
            "mono_film",
            "flexible",
            "3.80",
            "sachet_packet",
        ),
        (
            "wheel",
            "Wheel",
            "হুইল",
            "#047857",
            "mono_film",
            "flexible",
            "4.00",
            "sachet_packet",
        ),
        (
            "lifebuoy",
            "Lifebuoy",
            "লাইফবয়",
            "#DC2626",
            "multilayer",
            "flexible",
            "2.20",
            "sachet_packet",
        ),
        (
            "surf_excel",
            "Surf Excel",
            "সার্ফ এক্সেল",
            "#2563EB",
            "multilayer",
            "flexible",
            "3.60",
            "sachet_packet",
        ),
        (
            "pran",
            "Pran",
            "প্রাণ",
            "#EA580C",
            "pet",
            "rigid",
            "18.50",
            "pet_bottle",
        ),
        (
            "aci",
            "ACI Pure",
            "এসিআই পিওর",
            "#7C3AED",
            "mono_film",
            "flexible",
            "5.20",
            "polythene_film",
        ),
        (
            "fresh",
            "Fresh",
            "ফ্রেশ",
            "#0284C7",
            "pet",
            "rigid",
            "19.00",
            "pet_bottle",
        ),
        (
            "radhuni",
            "Radhuni",
            "রাঁধুনী",
            "#B45309",
            "multilayer",
            "flexible",
            "3.10",
            "sachet_packet",
        ),
    ]
    brands: list[dict[str, Any]] = []
    skus: list[dict[str, Any]] = []
    for key, name_en, name_bn, color, pack_type, epr_cat, weight_g, det_cls in brand_specs:
        b_id = _seed_uuid(f"brand:{key}")
        brands.append(
            {
                "id": b_id,
                "company_id": company_id,
                "key": key,
                "name_en": name_en,
                "name_bn": name_bn,
                "color": color,
                "created_at": _BASE_TIME,
            }
        )
        skus.append(
            {
                "id": _seed_uuid(f"sku:{key}:default"),
                "brand_id": b_id,
                "name": f"{name_en} Standard Pack",
                "pack_type": pack_type,
                "epr_category": epr_cat,
                "unit_weight_g": Decimal(weight_g),
                "detector_class": det_cls,
                "created_at": _BASE_TIME,
            }
        )

    # The history below keeps to the first brands, so loading the seed again changes no old record.
    history_skus = list(skus)
    for key, name_en, name_bn, color in _SNACK_BRANDS:
        brands.append(
            {
                "id": _seed_uuid(f"brand:{key}"),
                "company_id": company_id,
                "key": key,
                "name_en": name_en,
                "name_bn": name_bn,
                "color": color,
                "created_at": _BASE_TIME,
            }
        )
    for key, name in [*((key, name) for key, name, _, _ in _SNACK_BRANDS), ("pran", "Pran")]:
        skus.append(
            {
                "id": _seed_uuid(f"sku:{key}:snack"),
                "brand_id": _seed_uuid(f"brand:{key}"),
                "name": f"{name} snack packet",
                "pack_type": "multilayer",
                "epr_category": "flexible",
                "unit_weight_g": _SNACK_WEIGHT_G,
                "detector_class": "sachet_packet",
                "created_at": _BASE_TIME,
            }
        )

    # Made-up tonnages, chosen so that the seeded history is part of the way to the 15% target.
    obligation_targets = [
        ("rigid", Decimal("100000.000")),
        ("flexible", Decimal("200000.000")),
        ("eps", Decimal("500.000")),
        ("single_use", Decimal("1000.000")),
        ("other", Decimal("500.000")),
    ]
    obligations = [
        {
            "id": _seed_uuid(f"obligation:y1:{cat}"),
            "company_id": company_id,
            "epr_year": 1,
            "category": cat,
            "placed_on_market_kg": pom_kg,
            "collect_target_pct": Decimal("15.00"),
            "recycle_target_pct": Decimal("7.50"),
            "created_at": _BASE_TIME,
        }
        for cat, pom_kg in obligation_targets
    ]

    shop_specs = [
        (
            "S-014",
            "Jamal Store",
            "Md. Jamal Uddin",
            "+8801711000014",
            "Mirpur",
            23.8069,
            90.3687,
            "approved",
            shop_owner_id,
        ),
        (
            "S-015",
            "Rahim Mudi",
            "Abdur Rahim",
            "+8801711001123",
            "Mirpur",
            23.8121,
            90.3652,
            "approved",
            None,
        ),
        (
            "S-016",
            "Bismillah Enterprise",
            "Kamal Mia",
            "+8801711001124",
            "Mirpur",
            23.8035,
            90.3714,
            "approved",
            None,
        ),
        (
            "S-017",
            "Mayer Doa Store",
            "Rashedul Islam",
            "+8801711001125",
            "Mirpur",
            23.8150,
            90.3610,
            "approved",
            None,
        ),
        (
            "S-018",
            "Al-Amin General Store",
            "Al-Amin",
            "+8801711001126",
            "Uttara",
            23.8759,
            90.3795,
            "approved",
            None,
        ),
        (
            "S-019",
            "Shapla Store",
            "Habibur Rahman",
            "+8801711001127",
            "Uttara",
            23.8722,
            90.3881,
            "approved",
            None,
        ),
        (
            "S-020",
            "Bhai Bhai Dokan",
            "Nazrul Islam",
            "+8801711001128",
            "Uttara",
            23.8684,
            90.3910,
            "approved",
            None,
        ),
        (
            "S-021",
            "Sajib Store",
            "Sajib Hossain",
            "+8801711001129",
            "Uttara",
            23.8791,
            90.3842,
            "approved",
            None,
        ),
        (
            "S-031",
            "Karim Corner Shop",
            "Abdul Karim",
            "+8801711001130",
            "Mirpur",
            23.8091,
            90.3740,
            "pending",
            None,
        ),
        (
            "S-032",
            "Padma Groceries",
            "Mizanur Rahman",
            "+8801711001131",
            "Uttara",
            23.8655,
            90.3822,
            "pending",
            None,
        ),
    ]
    shops: list[dict[str, Any]] = []
    approved_shop_ids: list[UUID] = []
    for idx, (code, name, owner, phone, thana, lat, lng, status_val, owner_uid) in enumerate(
        shop_specs
    ):
        s_id = _seed_uuid(f"shop:{code}")
        is_approved = status_val == "approved"
        if is_approved:
            approved_shop_ids.append(s_id)
        if idx in (0, 4):
            bin_kg = Decimal("42.500")
        elif is_approved:
            bin_kg = Decimal("18.200")
        else:
            bin_kg = Decimal("0.000")
        shops.append(
            {
                "id": s_id,
                "code": code,
                "owner_user_id": owner_uid,
                "name": name,
                "owner_name": owner,
                "phone": phone,
                "thana": thana,
                "address": f"Road {idx + 1}, {thana}, Dhaka",
                "lat": lat,
                "lng": lng,
                "status": status_val,
                "bin_capacity_kg": Decimal("50.000"),
                "bin_current_kg": bin_kg,
                "commission_bdt_per_kg": _COMMISSION_PER_KG,
                "applied_at": _BASE_TIME - timedelta(days=30),
                "approved_at": _BASE_TIME - timedelta(days=29) if is_approved else None,
                "approved_by": admin_id if is_approved else None,
                "created_at": _BASE_TIME - timedelta(days=30),
            }
        )

    collectors: list[dict[str, Any]] = []
    for idx in range(50):
        code = "P-0217" if idx == 0 else f"P-{218 + idx:04d}"
        phone = "+8801712344521" if idx == 0 else f"+880171234{4522 + idx:04d}"
        name = "Rokeya" if idx == 0 else f"Collector {idx + 1:02d}"
        shop_id = approved_shop_ids[idx % len(approved_shop_ids)]
        collectors.append(
            {
                "id": _seed_uuid(f"collector:{code}"),
                "code": code,
                "phone": phone,
                "phone_hash": None,
                "name": name,
                "payout_msisdn": phone,
                "reward_pref": "bkash" if idx % 4 != 0 else "discount",
                "registered_shop_id": shop_id,
                "daily_cap_kg": Decimal("15.000"),
                "consent_at": _BASE_TIME - timedelta(days=20),
                "erased_at": None,
                "created_at": _BASE_TIME - timedelta(days=20),
            }
        )

    destinations = [
        {
            "id": _seed_uuid("dest:recycler-a"),
            "name": "Recycler A (Mono-Film)",
            "kind": "recycler",
            "lat": 23.7812,
            "lng": 90.3490,
            "accepts": ["mono_film"],
            "price_bdt_per_kg": Decimal("22.00"),
            "created_at": _BASE_TIME,
        },
        {
            "id": _seed_uuid("dest:recycler-c"),
            "name": "Recycler C (PET)",
            "kind": "recycler",
            "lat": 23.8901,
            "lng": 90.4012,
            "accepts": ["pet", "rigid_other"],
            "price_bdt_per_kg": Decimal("35.00"),
            "created_at": _BASE_TIME,
        },
        {
            "id": _seed_uuid("dest:partner-b"),
            "name": "Partner B (Cement Kiln Energy Recovery)",
            "kind": "energy_recovery",
            "lat": 23.9210,
            "lng": 90.3120,
            "accepts": ["multilayer", "other"],
            "price_bdt_per_kg": Decimal("14.00"),
            "created_at": _BASE_TIME,
        },
    ]

    vehicles = [
        {
            "id": _seed_uuid("vehicle:van-01"),
            "name": "Phero Pickup Van 01",
            "capacity_kg": Decimal("300.000"),
            "depot_lat": 23.8103,
            "depot_lng": 90.4125,
            "created_at": _BASE_TIME,
        }
    ]

    rng = random.Random(20261212)
    dropoffs: list[dict[str, Any]] = []
    dropoff_shares: list[dict[str, Any]] = []
    for idx in range(historical_dropoffs):
        d_code = f"D-S{idx + 1:05d}"
        d_id = _seed_uuid(f"dropoff:{d_code}")
        shop_id = approved_shop_ids[idx % len(approved_shop_ids)]
        collector = collectors[idx % len(collectors)]
        kg_tenths = rng.randint(5, 45)
        typed_kg = (Decimal(kg_tenths) / Decimal("10")).quantize(Decimal("0.001"))
        payout_whole = (typed_kg * _PAYOUT_PER_KG).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        payout_bdt = payout_whole.quantize(Decimal("0.01"))
        commission_bdt = (typed_kg * _COMMISSION_PER_KG).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        ts = _BASE_TIME - timedelta(hours=rng.randint(1, 24 * 120))
        sku = history_skus[idx % len(history_skus)]

        dropoffs.append(
            {
                "id": d_id,
                "code": d_code,
                "shop_id": shop_id,
                "collector_id": collector["id"],
                "typed_kg": typed_kg,
                "all_items_on_mat": typed_kg <= Decimal("1.500"),
                "reward": collector["reward_pref"],
                "status": "paid",
                "reasons": [],
                "anomaly_score": 0.12,
                "expected_kg": typed_kg,
                "scale_kg": typed_kg,
                "gps_lat": 23.8069,
                "gps_lng": 90.3687,
                "gps_distance_m": 12.0,
                "exif_taken_at": ts,
                "captured_at": ts,
                "received_at": ts,
                "decided_at": ts + timedelta(seconds=6),
                "payout_bdt": payout_bdt,
                "commission_bdt": commission_bdt,
                "retakes": 0,
                "idempotency_key": f"seed:{d_code}",
                "agent_thread_id": str(d_id),
                "model_versions": {"detector": "seed-v0", "brand": "seed-v0"},
                "seed": True,
                "created_at": ts,
            }
        )
        dropoff_shares.append(
            {
                "dropoff_id": d_id,
                "brand_id": sku["brand_id"],
                "sku_id": sku["id"],
                "epr_category": sku["epr_category"],
                "items": max(1, int(typed_kg * Decimal("15"))),
                "share_pct": Decimal("100.00"),
                "kg": typed_kg.quantize(Decimal("0.0001")),
                "created_at": ts,
            }
        )

    return SeedPlan(
        companies=companies,
        users=users,
        brands=brands,
        skus=skus,
        obligations=obligations,
        shops=shops,
        collectors=collectors,
        destinations=destinations,
        vehicles=vehicles,
        dropoffs=dropoffs,
        dropoff_shares=dropoff_shares,
    )


async def _bulk_insert_ignore(
    session: AsyncSession,
    model: type[Any],
    rows: list[dict[str, Any]],
    *,
    batch_size: int = 500,
) -> None:
    for start in range(0, len(rows), batch_size):
        chunk = rows[start : start + batch_size]
        stmt = pg_insert(model).values(chunk).on_conflict_do_nothing()
        await session.execute(stmt)


async def seed_database(session: AsyncSession, *, historical_dropoffs: int = 5000) -> SeedPlan:
    """Idempotently load the demo dataset into PostgreSQL."""
    plan = build_seed_plan(historical_dropoffs=historical_dropoffs)

    await _bulk_insert_ignore(session, CompanyOrm, plan.companies)
    await _bulk_insert_ignore(session, UserOrm, plan.users)
    await _bulk_insert_ignore(session, BrandOrm, plan.brands)
    await _bulk_insert_ignore(session, SkuOrm, plan.skus)
    await _bulk_insert_ignore(session, EprObligationOrm, plan.obligations)
    await _bulk_insert_ignore(session, ShopOrm, plan.shops)
    await _bulk_insert_ignore(session, CollectorOrm, plan.collectors)
    await _bulk_insert_ignore(session, DestinationOrm, plan.destinations)
    await _bulk_insert_ignore(session, VehicleOrm, plan.vehicles)
    await _bulk_insert_ignore(session, DropoffOrm, plan.dropoffs)
    await _bulk_insert_ignore(session, DropoffShareOrm, plan.dropoff_shares)

    # Append a genesis PII-free ledger entry only if the ledger is currently empty.
    ledger_count = (await session.execute(select(func.count(LedgerEntryOrm.seq)))).scalar_one()
    if ledger_count == 0 and plan.dropoffs:
        first_dropoff = plan.dropoffs[0]
        ledger_repo = SqlAlchemyLedgerRepository(session)
        await ledger_repo.append(
            LedgerEvent(
                event_type=LedgerEventType.DROPOFF_ACCEPTED,
                entity_type="dropoff",
                entity_id=first_dropoff["id"],
                payload={
                    "dropoff_code": first_dropoff["code"],
                    "typed_kg": str(first_dropoff["typed_kg"]),
                    "seed": True,
                },
            )
        )

    await session.commit()
    return plan


async def _main() -> None:
    settings = Settings()
    engine = create_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    try:
        async with session_factory() as session:
            await seed_database(session)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
