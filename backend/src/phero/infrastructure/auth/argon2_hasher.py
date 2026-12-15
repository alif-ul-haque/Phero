"""Argon2id password hasher implementing PasswordHasher (FR-AUTH-02, buildplan §9.9)."""

from __future__ import annotations

from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


class Argon2PasswordHasher:
    """Production Argon2id password hasher backed by argon2-cffi."""

    def __init__(self) -> None:
        self._hasher = Argon2Hasher()

    def hash(self, plain: str) -> str:
        return self._hasher.hash(plain)

    def verify(self, plain: str, hashed: str) -> bool:
        try:
            return self._hasher.verify(hashed, plain)
        except (VerifyMismatchError, InvalidHashError, VerificationError):
            return False
