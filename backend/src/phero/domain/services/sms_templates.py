"""Reviewed Bangla SMS templates with Bangla digits (FR-PAY-04/06, UI-03, never LLM text)."""

from __future__ import annotations

from decimal import Decimal

_BANGLA_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def to_bangla_digits(text: str) -> str:
    """Convert ASCII digits 0-9 into Bangla digits ০-৯."""
    return text.translate(_BANGLA_DIGITS)


def _format_kg(kg: Decimal) -> str:
    normalized = f"{kg.normalize():f}"
    if "." in normalized:
        normalized = normalized.rstrip("0").rstrip(".")
    return to_bangla_digits(normalized)


def _format_taka(amount_bdt: Decimal) -> str:
    whole = amount_bdt.quantize(Decimal("1"))
    return to_bangla_digits(f"{whole:f}")


def render_payout_sms(
    *,
    dropoff_code: str,
    typed_kg: Decimal,
    amount_bdt: Decimal,
    month_income_bdt: Decimal | None = None,
    simulated: bool = False,
) -> str:
    """Render reviewed Bangla payout confirmation SMS (FR-PAY-04, FR-PAY-06)."""
    kg_bn = _format_kg(typed_kg)
    tk_bn = _format_taka(amount_bdt)
    parts = [f"ফেরো ({dropoff_code}): {kg_bn} কেজি প্লাস্টিক যাচাই হয়েছে। {tk_bn} টাকা পাঠানো হয়েছে।"]
    if month_income_bdt is not None:
        month_bn = _format_taka(month_income_bdt)
        parts.append(f"এই মাসে মোট আয়: {month_bn} টাকা।")
    if simulated:
        parts.append("[সিমুলেটেড]")
    return " ".join(parts)


def render_held_sms(*, dropoff_code: str) -> str:
    """Render reviewed Bangla SMS when a drop-off is held for admin review."""
    return f"ফেরো ({dropoff_code}): আপনার জমাটি যাচাইয়ের জন্য অপেক্ষমাণ আছে। অনুমোদনের পর টাকা পাঠানো হবে।"


def render_rejected_sms(*, dropoff_code: str) -> str:
    """Render reviewed Bangla SMS when a drop-off is blocked or rejected."""
    return f"ফেরো ({dropoff_code}): আপনার জমাটি অনুমোদিত হয়নি। কোনো টাকা পাঠানো হয়নি।"
