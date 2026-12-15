"""In-memory fake implementing ObjectStorage with presigned URL TTL enforcement."""

from __future__ import annotations

from phero.domain.errors import NotFoundError

MAX_PRESIGN_TTL_S = 900


class FakeObjectStorage:
    """In-memory object store enforcing NFR-SEC-06 (presigned URL TTL <= 15 min)."""

    def __init__(self, *, base_url: str = "https://fake-storage.local") -> None:
        self.base_url = base_url.rstrip("/")
        self._objects: dict[str, tuple[bytes, str]] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self._objects[key] = (data, content_type)

    async def get(self, key: str) -> bytes:
        item = self._objects.get(key)
        if item is None:
            raise NotFoundError(f"Object not found: {key}")
        return item[0]

    async def presign_get(self, key: str, ttl_s: int = 900) -> str:
        if ttl_s <= 0 or ttl_s > MAX_PRESIGN_TTL_S:
            raise ValueError(f"Presigned URL ttl_s must be between 1 and {MAX_PRESIGN_TTL_S}")
        if key not in self._objects:
            raise NotFoundError(f"Object not found: {key}")
        return f"{self.base_url}/{key}?ttl={ttl_s}"
