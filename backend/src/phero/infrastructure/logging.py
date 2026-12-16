"""Structured JSON logging with PII phone masking (NFR-OBS-01, NFR-PRIV-03)."""

from __future__ import annotations

import logging
import re
from collections.abc import MutableMapping
from typing import Any

import structlog

# Matches Bangladesh mobile numbers like 01712344521, 01712-344521, +8801712344521.
_BD_PHONE_RE = re.compile(r"(?:\+?88)?(01[3-9]\d{2})[-\s]?(\d{2})(\d{4})\b")


def mask_phone_text(value: str) -> str:
    """Mask Bangladesh phone numbers in text as 01712-••4521."""
    return _BD_PHONE_RE.sub(r"\1-••\3", value)


def _mask_value(value: Any) -> Any:
    if isinstance(value, str):
        return mask_phone_text(value)
    if isinstance(value, dict):
        return {k: _mask_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_mask_value(v) for v in value]
    return value


def mask_pii_processor(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    """Structlog processor that masks phone numbers across all log fields."""
    for key, val in list(event_dict.items()):
        event_dict[key] = _mask_value(val)
    return event_dict


def configure_logging(log_level: str = "INFO") -> None:
    """Configure structlog to emit JSON logs to stdout with contextvars support."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(level=level, format="%(message)s")

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            # Before masking: an error message can contain a phone number too.
            structlog.processors.format_exc_info,
            mask_pii_processor,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
