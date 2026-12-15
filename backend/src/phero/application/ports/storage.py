"""Object storage port for drop-off photos (buildplan §3.7, NFR-SEC-06)."""

from __future__ import annotations

from typing import Protocol


class ObjectStorage(Protocol):
    """Port implemented by MinIO/S3, local disk, and in-memory fake adapters."""

    async def put(self, key: str, data: bytes, content_type: str) -> None: ...

    async def get(self, key: str) -> bytes: ...

    async def presign_get(self, key: str, ttl_s: int = 900) -> str: ...
