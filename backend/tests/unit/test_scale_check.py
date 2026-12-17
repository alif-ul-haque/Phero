"""The scale photo confirms, contradicts, or says nothing about the typed weight (FR-VER-05)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from phero.domain.reason_codes import ReasonCode
from phero.domain.services.scale import ScaleCheck, check_scale
from phero.domain.values import Kg


def look(typed: str, *numbers: str) -> ScaleCheck:
    return check_scale(Kg(Decimal(typed)), numbers, tolerance=Decimal("0.05"))


@pytest.mark.parametrize("shown", ["2.45", "2.450", "2.34", "2.57"])
def test_the_same_weight_within_five_percent_passes(shown: str) -> None:
    result = look("2.45", shown)
    assert not result.check.is_raised
    assert result.check.code is ReasonCode.SCALE_MISMATCH
    assert result.scale_kg == Decimal(shown)


@pytest.mark.parametrize("shown", ["2.32", "2.58", "24.50", "0.245"])
def test_another_weight_is_a_mismatch(shown: str) -> None:
    result = look("2.45", shown)
    assert result.check.is_raised and result.check.code is ReasonCode.SCALE_MISMATCH
    assert result.scale_kg == Decimal(shown)


def test_the_rounding_of_a_small_weight_is_not_a_mismatch() -> None:
    assert not look("0.05", "0.054").check.is_raised


def test_digits_without_the_point_can_contradict_but_never_confirm() -> None:
    same_digits = look("2.45", "2450")
    assert same_digits.check.code is ReasonCode.SCALE_UNREADABLE
    assert same_digits.check.value == "2450"
    ten_times_more = look("24.5", "2450")  # It may be 2.450 kg. We do not call this verified.
    assert ten_times_more.check.code is ReasonCode.SCALE_UNREADABLE
    other_digits = look("2.45", "1380")
    assert other_digits.check.code is ReasonCode.SCALE_MISMATCH
    assert other_digits.scale_kg is None


@pytest.mark.parametrize("numbers", [(), ("30",), ("1.200", "60.00"), ("1.200", "7200"), ("8",)])
def test_in_doubt_the_display_is_unreadable(numbers: tuple[str, ...]) -> None:
    result = look("2.45", *numbers)
    assert result.check.code is ReasonCode.SCALE_UNREADABLE
    assert result.scale_kg is None


def test_a_price_next_to_the_right_weight_does_not_matter() -> None:
    result = look("2.45", "120.00", "2.450", "294.0")
    assert not result.check.is_raised and result.scale_kg == Decimal("2.450")
