"""Use cases for shops, collectors, admin shop decisions, and brand accounts (BE-04)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from phero.application.ports.auth import AuthRepository, PasswordHasher, Principal, UserRecord
from phero.application.ports.network import (
    CollectorRecord,
    CollectorRepository,
    CompanyRecord,
    CompanyRepository,
    ShopRecord,
    ShopRepository,
)
from phero.domain.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from phero.domain.values import (
    CompanyKind,
    GeoPoint,
    Kg,
    Phone,
    RewardType,
    ShopStatus,
    Taka,
    UserRole,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _parse_phone(raw_phone: str) -> Phone:
    try:
        return Phone(raw_phone)
    except ValueError as exc:
        raise ValidationError(
            "Invalid Bangladesh mobile phone number.",
            code="INVALID_PHONE",
            title="Invalid phone number",
        ) from exc


def ensure_shop_approved(shop: ShopRecord) -> None:
    """Enforce FR-SHOP-02: only approved shops can register collectors or record drop-offs."""
    if shop.status != ShopStatus.APPROVED:
        raise ForbiddenError(
            f"Shop {shop.code} is not approved (current status: {shop.status.value}).",
            code="SHOP_NOT_APPROVED",
            title="Shop not approved",
        )


@dataclass(frozen=True, slots=True)
class ApplyShopInput:
    name: str
    owner_name: str
    phone: str
    thana: str
    address: str
    lat: float
    lng: float


@dataclass(frozen=True, slots=True)
class RegisterCollectorInput:
    phone: str
    name: str
    payout_msisdn: str
    reward_pref: RewardType
    consent_granted: bool


class ApplyShop:
    """Register a new partner shop application (starts as pending, FR-SHOP-01)."""

    def __init__(
        self,
        *,
        shop_repo: ShopRepository,
        auth_repo: AuthRepository,
        commission_bdt_per_kg: Decimal,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._shop_repo = shop_repo
        self._auth_repo = auth_repo
        self._commission_bdt_per_kg = commission_bdt_per_kg
        self._clock = clock

    async def execute(self, data: ApplyShopInput) -> ShopRecord:
        phone = _parse_phone(data.phone)
        try:
            GeoPoint(lat=data.lat, lng=data.lng)
        except ValueError as exc:
            raise ValidationError(str(exc), code="INVALID_COORDINATES") from exc

        existing_user = await self._auth_repo.get_user_by_phone(phone)
        if existing_user is None:
            owner_user = await self._auth_repo.create_user(
                UserRecord(
                    id=uuid4(),
                    role=UserRole.SHOPKEEPER,
                    display_name=data.owner_name.strip(),
                    phone=phone.e164,
                    email=None,
                    password_hash=None,
                    company_id=None,
                    status="active",
                )
            )
            owner_user_id = owner_user.id
        else:
            owner_user_id = existing_user.id

        code = await self._shop_repo.next_code()
        now = self._clock()
        shop = ShopRecord(
            id=uuid4(),
            code=code,
            owner_user_id=owner_user_id,
            name=data.name.strip(),
            owner_name=data.owner_name.strip(),
            phone=phone.e164,
            thana=data.thana.strip(),
            address=data.address.strip(),
            lat=data.lat,
            lng=data.lng,
            status=ShopStatus.PENDING,
            bin_capacity_kg=Kg(Decimal("50")),
            bin_current_kg=Kg(Decimal("0")),
            commission_bdt_per_kg=Taka(self._commission_bdt_per_kg),
            applied_at=now,
            approved_at=None,
            approved_by=None,
        )
        return await self._shop_repo.add(shop)


class GetMyShop:
    """Return the signed-in shopkeeper's own shop (FR-SHOP-05)."""

    def __init__(self, *, shop_repo: ShopRepository) -> None:
        self._shop_repo = shop_repo

    async def execute(self, principal: Principal) -> ShopRecord:
        shop: ShopRecord | None = None
        if principal.shop_id is not None:
            shop = await self._shop_repo.get(principal.shop_id)
        if shop is None:
            shop = await self._shop_repo.get_by_owner(principal.user_id)
        if shop is None:
            raise NotFoundError("No shop is linked to this account.")
        return shop


class ListAdminShops:
    """List shops filtered by approval status for the admin review queue (FR-SHOP-02)."""

    def __init__(self, *, shop_repo: ShopRepository) -> None:
        self._shop_repo = shop_repo

    async def execute(
        self,
        *,
        status: ShopStatus | None = ShopStatus.PENDING,
        limit: int = 20,
    ) -> list[ShopRecord]:
        return await self._shop_repo.list_by_status(status=status, limit=limit)


class DecideShop:
    """Approve or reject a pending partner shop application (FR-SHOP-02)."""

    def __init__(
        self,
        *,
        shop_repo: ShopRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._shop_repo = shop_repo
        self._clock = clock

    async def execute(
        self,
        *,
        shop_id: UUID,
        approve: bool,
        reviewer_id: UUID,
    ) -> tuple[ShopRecord, datetime]:
        shop = await self._shop_repo.get(shop_id)
        if shop is None:
            raise NotFoundError("Shop not found.")
        if shop.status != ShopStatus.PENDING:
            raise ConflictError(
                f"Shop {shop.code} is already {shop.status.value} and cannot be decided again.",
                code="INVALID_SHOP_STATE",
                title="Shop already decided",
            )

        now = self._clock()
        new_status = ShopStatus.APPROVED if approve else ShopStatus.REJECTED
        updated = await self._shop_repo.update_status(
            shop_id,
            status=new_status,
            approved_at=now if approve else None,
            approved_by=reviewer_id if approve else None,
        )
        return updated, now


class FindCollectors:
    """Search collectors by BD phone ignoring spaces/dashes (FR-SHOP-04)."""

    def __init__(self, *, collector_repo: CollectorRepository) -> None:
        self._collector_repo = collector_repo

    async def execute(self, *, raw_phone: str | None) -> list[CollectorRecord]:
        if raw_phone is None or not raw_phone.strip():
            return await self._collector_repo.list_recent(limit=50)
        phone = _parse_phone(raw_phone)
        found = await self._collector_repo.find_by_phone(phone)
        return [found] if found is not None else []


class RegisterCollector:
    """Register a collector at an approved partner shop with consent timestamp (FR-SHOP-03)."""

    def __init__(
        self,
        *,
        shop_repo: ShopRepository,
        collector_repo: CollectorRepository,
        daily_cap_kg: Decimal,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._shop_repo = shop_repo
        self._collector_repo = collector_repo
        self._daily_cap_kg = daily_cap_kg
        self._clock = clock

    async def execute(
        self,
        *,
        principal: Principal,
        data: RegisterCollectorInput,
    ) -> CollectorRecord:
        shop: ShopRecord | None = None
        if principal.shop_id is not None:
            shop = await self._shop_repo.get(principal.shop_id)
        if shop is None:
            shop = await self._shop_repo.get_by_owner(principal.user_id)
        if shop is None:
            raise NotFoundError("No shop is linked to this account.")
        ensure_shop_approved(shop)

        phone = _parse_phone(data.phone)
        payout_msisdn = _parse_phone(data.payout_msisdn)
        existing = await self._collector_repo.find_by_phone(phone)
        if existing is not None:
            raise ConflictError(
                "A collector with this phone number is already registered.",
                code="COLLECTOR_EXISTS",
                title="Collector already exists",
            )

        now = self._clock()
        code = await self._collector_repo.next_code()
        collector = CollectorRecord(
            id=uuid4(),
            code=code,
            phone=phone,
            name=data.name.strip(),
            payout_msisdn=payout_msisdn,
            reward_pref=data.reward_pref,
            registered_shop_id=shop.id,
            daily_cap_kg=Kg(self._daily_cap_kg),
            consent_at=now if data.consent_granted else None,
            created_at=now,
        )
        return await self._collector_repo.add(collector)


class CreateCompany:
    """Create a brand/producer/importer/PRO tenant (admin)."""

    def __init__(
        self,
        *,
        company_repo: CompanyRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._company_repo = company_repo
        self._clock = clock

    async def execute(self, *, name: str, kind: CompanyKind) -> CompanyRecord:
        company = CompanyRecord(
            id=uuid4(),
            name=name.strip(),
            kind=kind,
            created_at=self._clock(),
        )
        return await self._company_repo.add_company(company)


class CreateBrandUser:
    """Provision an Argon2-hashed brand/PRO user scoped to a company (admin)."""

    def __init__(
        self,
        *,
        company_repo: CompanyRepository,
        auth_repo: AuthRepository,
        password_hasher: PasswordHasher,
    ) -> None:
        self._company_repo = company_repo
        self._auth_repo = auth_repo
        self._password_hasher = password_hasher

    async def execute(
        self,
        *,
        company_id: UUID,
        email: str,
        display_name: str,
        password: str,
    ) -> UserRecord:
        company = await self._company_repo.get_company(company_id)
        if company is None:
            raise NotFoundError("Company not found.")

        normalized_email = email.strip().lower()
        existing = await self._auth_repo.get_user_by_email(normalized_email)
        if existing is not None:
            raise ConflictError(
                "An account with this email already exists.",
                code="EMAIL_EXISTS",
                title="Email already registered",
            )

        user = UserRecord(
            id=uuid4(),
            role=UserRole.BRAND,
            display_name=display_name.strip(),
            phone=None,
            email=normalized_email,
            password_hash=self._password_hasher.hash(password),
            company_id=company_id,
            status="active",
        )
        return await self._auth_repo.create_user(user)
