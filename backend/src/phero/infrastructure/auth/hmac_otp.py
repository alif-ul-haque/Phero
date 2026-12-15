"""HMAC-SHA256 OTP generator and constant-time verifier (FR-AUTH-01, buildplan §9.9)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from uuid import UUID


class HmacOtpHasher:
    """Generates 6-digit OTP codes and hashes them with HMAC-SHA256 keyed by JWT_SECRET."""

    def __init__(self, *, secret: str) -> None:
        self._secret = secret.encode("utf-8")

    def generate_code(self) -> str:
        return f"{secrets.randbelow(1_000_000):06d}"

    def hash_code(self, challenge_id: UUID, code: str) -> str:
        message = f"{challenge_id}:{code}".encode()
        return hmac.new(self._secret, message, hashlib.sha256).hexdigest()

    def verify_code(self, challenge_id: UUID, code: str, expected_hash: str) -> bool:
        computed = self.hash_code(challenge_id, code)
        return hmac.compare_digest(computed, expected_hash)
