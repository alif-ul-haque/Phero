"""Removes personal data from text before it leaves the server or is stored (NFR-PRIV-03)."""

from __future__ import annotations

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Any long row of digits: phone numbers, NID and account numbers. Amounts in kg are shorter.
_LONG_NUMBER = re.compile(r"(?<![\d০-৯])\+?[\d০-৯](?:[ -]?[\d০-৯]){8,}(?![\d০-৯])")


def mask_personal_data(text: str) -> str:
    """Replace email addresses and long numbers with a placeholder."""
    return _LONG_NUMBER.sub("[number]", _EMAIL.sub("[email]", text))
