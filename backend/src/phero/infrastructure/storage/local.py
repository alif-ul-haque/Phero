"""Local disk ObjectStorage adapter for dev and offline modes (buildplan §3.3, NFR-SEC-06)."""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

from phero.domain.errors import NotFoundError

MAX_PRESIGN_TTL_S = 900


class LocalDiskStorage:
    """Stores drop-off photos in a folder and hands out signed links that stop working in time.

    The links are paths without a host name, so they also work from a phone on the same network.
    The API serves them (`presentation/api/local_storage.py`).
    """

    def __init__(
        self,
        *,
        root_dir: Path,
        secret: str,
        base_url: str = "/local-storage",
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._root = root_dir.resolve()
        self._secret = secret.encode()
        self._base_url = base_url.rstrip("/")
        self._clock = clock

    def _resolve_key(self, key: str) -> Path:
        clean = key.lstrip("/").replace("\\", "/")
        target = (self._root / clean).resolve()
        if not target.is_relative_to(self._root):
            raise ValueError("Storage key escapes root directory")
        return target

    def _sign(self, key: str, expires: int) -> str:
        return hmac.new(self._secret, f"photo:{expires}:{key}".encode(), hashlib.sha256).hexdigest()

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

    async def presign_get(self, key: str, ttl_s: int = 900) -> str:
        if ttl_s <= 0 or ttl_s > MAX_PRESIGN_TTL_S:
            raise ValueError(f"Presigned URL ttl_s must be between 1 and {MAX_PRESIGN_TTL_S}")
        key = key.lstrip("/")
        if not self._resolve_key(key).is_file():
            raise NotFoundError(f"Object not found: {key}")
        expires = int(self._clock()) + ttl_s
        return (
            f"{self._base_url}/{quote(key)}?expires={expires}&signature={self._sign(key, expires)}"
        )

    async def read_signed(self, key: str, *, expires: int, signature: str) -> bytes:
        """The photo behind a link, or NotFoundError when the link is old or was changed."""
        good = hmac.compare_digest(self._sign(key, expires).encode(), signature.encode())
        if not good or expires < self._clock():
            raise NotFoundError("This photo link is not valid any more.")
        return await self.get(key)
