"""FastAPI dependency helpers reading from app.state and auth headers."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from phero.config import Settings
from phero.container import Container

# OpenAPI v0 declares Bearer auth without enforcing real JWT validation until BE-03.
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
    """Extract an optional Bearer token for OpenAPI v0 stub endpoints (real auth in BE-03)."""
    return credentials.credentials if credentials is not None else None
