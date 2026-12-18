"""Auditor share-link repository port (BE-14, FR-LED-06)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ShareLinkRecord:
    """Persisted share link holding only SHA-256(token), never the plaintext token."""

    id: UUID
    company_id: UUID
    token_hash: str
    created_by: UUID
    expires_at: datetime
    created_at: datetime
    revoked_at: datetime | None = None


class ShareLinkRepository(Protocol):
    """Port for creating, listing, looking up, and revoking auditor share links."""

    async def create(self, link: ShareLinkRecord) -> ShareLinkRecord: ...

    async def list_by_company(self, company_id: UUID) -> list[ShareLinkRecord]: ...

    async def get_by_id(self, link_id: UUID) -> ShareLinkRecord | None: ...

    async def get_by_token_hash(self, token_hash: str) -> ShareLinkRecord | None: ...

    async def revoke(self, link_id: UUID, *, revoked_at: datetime) -> ShareLinkRecord: ...
