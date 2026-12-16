"""Local disk ObjectStorage adapter for dev and offline modes (buildplan §3.3, NFR-SEC-06)."""

from __future__ import annotations

from pathlib import Path

from phero.domain.errors import NotFoundError

MAX_PRESIGN_TTL_S = 900


class LocalDiskStorage:
    """Stores uploaded drop-off photos under a local root directory with path traversal guard."""

    def __init__(
        self,
        *,
        root_dir: Path,
        base_url: str = "http://localhost:8000/local-storage",
    ) -> None:
        self._root = root_dir.resolve()
        self._base_url = base_url.rstrip("/")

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

    async def presign_get(self, key: str, ttl_s: int = 900) -> str:
        if ttl_s <= 0 or ttl_s > MAX_PRESIGN_TTL_S:
            raise ValueError(f"Presigned URL ttl_s must be between 1 and {MAX_PRESIGN_TTL_S}")
        target = self._resolve_key(key)
        if not target.is_file():
            raise NotFoundError(f"Object not found: {key}")
        return f"{self._base_url}/{key.lstrip('/')}?ttl={ttl_s}"
