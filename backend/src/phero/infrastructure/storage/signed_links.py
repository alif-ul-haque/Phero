"""Photo links that the API serves itself and that stop working in time (NFR-SEC-06)."""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable
from urllib.parse import quote

from phero.domain.errors import NotFoundError

MAX_PRESIGN_TTL_S = 900


class SignedLinks:
    """Base of the storage adapters.

    The links are paths without a host name: the browser asks the API, and the API asks the
    storage. So MinIO needs no public address, and the links also work from a phone on the same
    network. `presentation/api/local_storage.py` serves them.
    """

    def __init__(
        self,
        *,
        secret: str,
        base_url: str = "/local-storage",
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._secret = secret.encode()
        self._base_url = base_url.rstrip("/")
        self._clock = clock

    async def get(self, key: str) -> bytes:
        raise NotImplementedError

    def _sign(self, key: str, expires: int) -> str:
        return hmac.new(self._secret, f"photo:{expires}:{key}".encode(), hashlib.sha256).hexdigest()

    async def presign_get(self, key: str, ttl_s: int = MAX_PRESIGN_TTL_S) -> str:
        if ttl_s <= 0 or ttl_s > MAX_PRESIGN_TTL_S:
            raise ValueError(f"Presigned URL ttl_s must be between 1 and {MAX_PRESIGN_TTL_S}")
        key = key.lstrip("/")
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
