"""Limits how often one user may ask for something expensive."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable, Hashable

from phero.domain.errors import RateLimitedError


class RateLimiter:
    """At most `limit` uses per key in any `window_s` seconds. Counts within one process."""

    def __init__(
        self, *, limit: int, window_s: float = 60.0, now: Callable[[], float] = time.monotonic
    ) -> None:
        self._limit = limit
        self._window_s = window_s
        self._now = now
        self._uses: dict[Hashable, deque[float]] = {}

    def use(self, key: Hashable) -> None:
        """Count one use, or raise `RateLimitedError` when there were too many."""
        now = self._now()
        oldest = now - self._window_s
        for other in [k for k, uses in self._uses.items() if uses[-1] <= oldest]:
            del self._uses[other]
        uses = self._uses.setdefault(key, deque())
        while uses and uses[0] <= oldest:
            uses.popleft()
        if len(uses) >= self._limit:
            raise RateLimitedError(
                f"At most {self._limit} questions in {self._window_s:.0f} seconds. "
                "Please wait a moment."
            )
        uses.append(now)
