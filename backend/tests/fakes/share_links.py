"""In-memory fake implementing ShareLinkRepository (BE-14)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from uuid import UUID

from phero.application.ports.share_links import ShareLinkRecord
from phero.domain.errors import NotFoundError


class FakeShareLinkRepository:
    """In-memory share-link store keyed by link_id with SHA-256 token lookup."""

    def __init__(self) -> None:
        self._links: dict[UUID, ShareLinkRecord] = {}

    async def create(self, link: ShareLinkRecord) -> ShareLinkRecord:
        self._links[link.id] = link
        return link

    async def list_by_company(self, company_id: UUID) -> list[ShareLinkRecord]:
        items = [link for link in self._links.values() if link.company_id == company_id]
        items.sort(key=lambda item: item.created_at, reverse=True)
        return items

    async def get_by_id(self, link_id: UUID) -> ShareLinkRecord | None:
        return self._links.get(link_id)

    async def get_by_token_hash(self, token_hash: str) -> ShareLinkRecord | None:
        for link in self._links.values():
            if link.token_hash == token_hash:
                return link
        return None

    async def revoke(self, link_id: UUID, *, revoked_at: datetime) -> ShareLinkRecord:
        existing = self._links.get(link_id)
        if existing is None:
            raise NotFoundError("Share link not found.")
        updated = replace(existing, revoked_at=revoked_at)
        self._links[link_id] = updated
        return updated
