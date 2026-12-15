"""FastAPI dependency helpers reading from app.state."""

from __future__ import annotations

from typing import cast

from fastapi import Request

from phero.config import Settings
from phero.container import Container


def get_container(request: Request) -> Container:
    """Return the composition-root Container attached to the app."""
    return cast(Container, request.app.state.container)


def get_settings(request: Request) -> Settings:
    """Return the Settings instance attached to the app."""
    return cast(Settings, request.app.state.settings)
