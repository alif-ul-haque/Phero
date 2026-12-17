"""Brand EPR progress, reporting, share-link, and public audit schemas (FR-EPR, FR-LED-06)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from phero.presentation.schemas.common import (
    DecimalStr,
    DestinationKind,
    EprCategory,
    PackType,
)
from phero.presentation.schemas.dropoffs import DropoffSummary


class CategoryProgress(BaseModel):
    category: EprCategory
    placed_on_market_kg: DecimalStr
    collect_target_pct: DecimalStr
    recycle_target_pct: DecimalStr
    target_kg: DecimalStr
    collected_kg: DecimalStr
    progress_pct: DecimalStr


class ThanaBreakdownItem(BaseModel):
    thana: str
    collected_kg: DecimalStr
    dropoffs_count: int = Field(ge=0)


class BrandProgressResponse(BaseModel):
    company_id: UUID
    company_name: str
    epr_year: int = Field(ge=1)
    categories: list[CategoryProgress]
    unattributed_kg: DecimalStr
    thanas: list[ThanaBreakdownItem]
    updated_at: datetime


class MonthlyTrendPoint(BaseModel):
    month: str = Field(examples=["2026-12"])
    collected_kg: DecimalStr
    dropoffs_count: int = Field(ge=0)


class BrandTrendResponse(BaseModel):
    months: list[MonthlyTrendPoint]


class PartnerShopPoint(BaseModel):
    id: UUID
    code: str = Field(examples=["S-014"])
    name: str
    thana: str
    lat: float
    lng: float
    collected_kg: DecimalStr
    dropoffs_count: int = Field(ge=0)


class BrandShopsResponse(BaseModel):
    items: list[PartnerShopPoint]


class SkuBreakdownItem(BaseModel):
    sku_id: UUID
    brand: str
    name: str
    pack_type: PackType
    epr_category: EprCategory
    items: int = Field(ge=0)
    kg: DecimalStr
    destination_kind: DestinationKind


class BrandSkusResponse(BaseModel):
    items: list[SkuBreakdownItem]


class ShareLinkCreateRequest(BaseModel):
    expires_in_days: int = Field(default=14, ge=1, le=30)


class ShareLinkResponse(BaseModel):
    id: UUID
    company_id: UUID
    token: str | None = Field(
        default=None,
        description="Plain token is returned only once on creation.",
    )
    audit_path: str | None = Field(default=None, examples=["/verify/demo-audit-token"])
    expires_at: datetime
    created_at: datetime
    revoked_at: datetime | None = None


class ShareLinkListResponse(BaseModel):
    items: list[ShareLinkResponse]


class AuditOverviewResponse(BaseModel):
    company_name: str
    epr_year: int
    ledger_ok: bool
    latest_seq: int
    latest_hash: str
    categories: list[CategoryProgress]
    batches: list[DropoffSummary]
    generated_at: datetime


class AskRequest(BaseModel):
    """One question to the EPR assistant (AG-06)."""

    question: str = Field(min_length=3, max_length=500, examples=["Do city collections count?"])
    lang: Literal["bn", "en"] = "bn"


class AskCitation(BaseModel):
    ref: str = Field(examples=["EPR-15"])
    heading: str
    excerpt: str
    source: str | None


class AskFact(BaseModel):
    name: str = Field(examples=["collected_kg_flexible"])
    value: str
    unit: Literal["kg", "pct", "count", "text"]


class AskGuard(BaseModel):
    numbers_ok: bool
    citations_ok: bool
    attempts: int = Field(ge=0, description="Drafts written by the language model")
    fallback: bool = Field(description="True when the answer was put together without the LLM")


class AskResponse(BaseModel):
    answer: str
    citations: list[AskCitation]
    facts: list[AskFact]
    guard: AskGuard
    refused: bool = Field(description="True when the question was not about EPR")
