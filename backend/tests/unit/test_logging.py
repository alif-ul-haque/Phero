"""Phone numbers never reach the logs, not even inside an error message (NFR-PRIV-03)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
import structlog

from phero.infrastructure.logging import configure_logging


@pytest.fixture(autouse=True)
def _restore_logging() -> Iterator[None]:
    yield
    structlog.reset_defaults()


def test_phone_in_an_error_message_is_masked(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging()
    try:
        raise ValueError("duplicate key: +8801712344521")
    except ValueError:
        structlog.get_logger().exception("save_failed", phone="01712-344521")
    logged = capsys.readouterr().out
    assert "ValueError: duplicate key" in logged
    assert "344521" not in logged
