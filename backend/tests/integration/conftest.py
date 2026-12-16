"""psycopg (the agent's memory) cannot use the default event loop of Windows."""

from __future__ import annotations

import asyncio
import sys

import pytest

if sys.platform == "win32":

    @pytest.fixture(scope="session")
    def event_loop_policy() -> asyncio.AbstractEventLoopPolicy:
        return asyncio.WindowsSelectorEventLoopPolicy()
