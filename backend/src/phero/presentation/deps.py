"""FastAPI dependencies for container access, JWT authentication, and role checks."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, cast

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from phero.application.ports.auth import Principal
from phero.config import Settings
from phero.container import Container
from phero.domain.errors import ForbiddenError, UnauthorizedError
from phero.domain.values import UserRole

_bearer_scheme = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    """Return the composition-root Container attached to the app."""
    return cast(Container, request.app.state.container)


def get_settings(request: Request) -> Settings:
    """Return the Settings instance attached to the app."""
    return cast(Settings, request.app.state.settings)


def optional_bearer_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> str | None:
    """Extract an optional Bearer token for remaining OpenAPI v0 stub routes."""
    return credentials.credentials if credentials is not None else None


def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    container: Annotated[Container, Depends(get_container)],
) -> Principal:
    """Verify the Bearer JWT and return the authenticated Principal (FR-AUTH-03/04)."""
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError(
            "Missing bearer authentication token.",
            code="UNAUTHORIZED",
            title="Authentication required",
        )
    return container.token_service.verify(credentials.credentials)


def require_roles(*allowed: UserRole) -> Callable[[Principal], Principal]:
    """Build a FastAPI dependency enforcing that the caller holds one of the allowed roles."""
    allowed_set = frozenset(allowed)

    def _check_role(
        principal: Annotated[Principal, Depends(get_current_principal)],
    ) -> Principal:
        if principal.role not in allowed_set:
            raise ForbiddenError(
                "You do not have permission to perform this action.",
                code="FORBIDDEN",
                title="Forbidden",
            )
        return principal

    return _check_role
