"""HS256 JWT token service implementing TokenService (FR-AUTH-03)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt

from phero.application.ports.auth import Principal
from phero.domain.errors import UnauthorizedError
from phero.domain.values import UserRole


def _utc_now() -> datetime:
    return datetime.now(UTC)


class PyJwtTokenService:
    """Issues and verifies HS256 JWT access tokens carrying role and tenant scope."""

    def __init__(
        self,
        *,
        secret: str,
        algorithm: str = "HS256",
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._clock = clock

    def issue(self, principal: Principal, *, ttl_min: int) -> str:
        now = self._clock()
        payload: dict[str, Any] = {
            "sub": str(principal.user_id),
            "role": principal.role.value,
            "shop_id": str(principal.shop_id) if principal.shop_id is not None else None,
            "company_id": str(principal.company_id) if principal.company_id is not None else None,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=ttl_min)).timestamp()),
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def verify(self, token: str) -> Principal:
        try:
            claims: dict[str, Any] = jwt.decode(
                token,
                self._secret,
                algorithms=[self._algorithm],
                options={"require": ["sub", "role", "exp", "iat"]},
            )
            user_id = UUID(str(claims["sub"]))
            role = UserRole(str(claims["role"]))
            raw_shop = claims.get("shop_id")
            raw_company = claims.get("company_id")
            shop_id = UUID(str(raw_shop)) if raw_shop else None
            company_id = UUID(str(raw_company)) if raw_company else None
            return Principal(
                user_id=user_id,
                role=role,
                shop_id=shop_id,
                company_id=company_id,
            )
        except jwt.ExpiredSignatureError as exc:
            raise UnauthorizedError(
                "Access token has expired.",
                code="TOKEN_EXPIRED",
                title="Token expired",
            ) from exc
        except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
            raise UnauthorizedError(
                "Invalid access token.",
                code="INVALID_TOKEN",
                title="Invalid token",
            ) from exc
