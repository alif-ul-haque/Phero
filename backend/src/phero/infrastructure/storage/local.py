"""Local disk ObjectStorage adapter for dev and offline modes (buildplan §3.3, NFR-SEC-06)."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from phero.domain.errors import NotFoundError
from phero.infrastructure.storage.signed_links import MAX_PRESIGN_TTL_S, SignedLinks


class LocalDiskStorage(SignedLinks):
    """Stores drop-off photos in a folder."""

    def __init__(
        self,
        *,
        root_dir: Path,
        secret: str,
        clock: Callable[[], float] = time.time,
    ) -> None:
        super().__init__(secret=secret, clock=clock)
        self._root = root_dir.resolve()

    def _resolve_key(self, key: str) -> Path:
        clean = key.lstrip("/").replace("\\", "/")
        target = (self._root / clean).resolve()
        if not target.is_relative_to(self._root):
            raise ValueError("Storage key escapes root directory")
        return target

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        _ = content_type
        target = self._resolve_key(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    async def get(self, key: str) -> bytes:
        target = self._resolve_key(key)
        if not target.is_file():
            raise NotFoundError(f"Object not found: {key}")
        return target.read_bytes()

    async def presign_get(self, key: str, ttl_s: int = MAX_PRESIGN_TTL_S) -> str:
        link = await super().presign_get(key, ttl_s)
        if not self._resolve_key(key).is_file():
            raise NotFoundError(f"Object not found: {key}")
        return link
