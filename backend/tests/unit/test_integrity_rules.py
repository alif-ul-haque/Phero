"""Fraud rules: limits, warnings and the values shown to an admin (FR-INT-01..07, 09)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from phero.domain.model.verification import CheckOutcome, CheckResult
from phero.domain.reason_codes import ReasonCode
from phero.domain.services.integrity import (
    IntegrityLimits,
    check_comparable,
    check_daily_cap,
    check_gps,
    check_photo_age,
    check_same_photo,
    check_similar_photo,
    check_velocity,
    day_start,
    distance_m,
)
from phero.domain.values import GeoPoint, Kg

LIMITS = IntegrityLimits(
    phash_block_max=6,
    phash_hold_max=12,
    gps_radius_m=100,
    velocity_collector_day=5,
    velocity_shop_hour=20,
    exif_max_skew=timedelta(minutes=15),
    mat_min_covered=0.05,
)
PASS, WARN, HOLD, BLOCK = (
    CheckOutcome.PASS,
    CheckOutcome.WARN,
    CheckOutcome.HOLD,
    CheckOutcome.BLOCK,
)
NOON = datetime(2026, 12, 16, 6, 0, tzinfo=UTC)  # 12:00 in Dhaka


def _result(check: CheckResult) -> tuple[ReasonCode, CheckOutcome]:
    return check.code, check.outcome


def test_same_file_blocks_and_names_the_earlier_dropoff() -> None:
    check = check_same_photo("D-1043")
    assert _result(check) == (ReasonCode.DUP_EXACT, BLOCK)
    assert check.matches == "D-1043"
    assert _result(check_same_photo(None)) == (ReasonCode.DUP_EXACT, PASS)


@pytest.mark.parametrize(
    ("distance", "expected"),
    [
        (0, (ReasonCode.DUP_NEAR, BLOCK)),
        (6, (ReasonCode.DUP_NEAR, BLOCK)),
        (7, (ReasonCode.SIMILAR_PHOTO, HOLD)),
        (12, (ReasonCode.SIMILAR_PHOTO, HOLD)),
        (13, (ReasonCode.DUP_NEAR, PASS)),
    ],
)
def test_similar_photo_limits(distance: int, expected: tuple[ReasonCode, CheckOutcome]) -> None:
    check = check_similar_photo(distance, "D-1043", LIMITS)
    assert _result(check) == expected
    assert check.value == str(distance)
    assert check.matches == ("D-1043" if check.is_raised else None)


def test_first_photo_ever_is_not_similar_to_anything() -> None:
    assert _result(check_similar_photo(None, None, LIMITS)) == (ReasonCode.DUP_NEAR, PASS)


def test_photo_that_cannot_be_compared_goes_to_a_person() -> None:
    assert _result(check_comparable(None, LIMITS)) == (ReasonCode.QUALITY_NO_MAT, HOLD)
    nearly_empty = check_comparable(0.012, LIMITS)
    assert _result(nearly_empty) == (ReasonCode.QUALITY_TOO_FEW_ITEMS, HOLD)
    assert (nearly_empty.value, nearly_empty.threshold) == ("1.2% of the mat", "5.0%")
    assert not check_comparable(0.05, LIMITS).is_raised


def test_gps_holds_only_outside_the_radius_and_warns_when_missing() -> None:
    assert _result(check_gps(100.0, LIMITS)) == (ReasonCode.GPS_FAR, PASS)
    assert _result(check_gps(100.4, LIMITS)) == (ReasonCode.GPS_FAR, HOLD)
    assert _result(check_gps(None, LIMITS)) == (ReasonCode.GPS_MISSING, WARN)


def test_distance_between_two_known_places() -> None:
    shop = GeoPoint(23.8069, 90.3687)
    assert distance_m(shop, shop) == 0
    # One thousandth of a degree of latitude is 111 m everywhere.
    assert distance_m(shop, GeoPoint(23.8079, 90.3687)) == pytest.approx(111.2, abs=0.5)
    # Of longitude it is less in Dhaka: 111 m x cos(23.8 degrees).
    assert distance_m(shop, GeoPoint(23.8069, 90.3697)) == pytest.approx(101.7, abs=0.5)


def test_daily_cap_includes_this_dropoff() -> None:
    cap = Kg(Decimal("15"))
    exactly = check_daily_cap(Decimal("13"), Kg(Decimal("2")), cap)
    over = check_daily_cap(Decimal("13"), Kg(Decimal("2.001")), cap)
    assert _result(exactly) == (ReasonCode.OVER_DAILY_CAP, PASS)
    assert _result(over) == (ReasonCode.OVER_DAILY_CAP, HOLD)
    assert (over.value, over.threshold) == ("15.001", "15.000")


def test_velocity_limits_for_the_collector_and_the_shop() -> None:
    at_limit = check_velocity(5, 20, LIMITS)
    assert [c.outcome for c in at_limit] == [PASS, PASS]
    over = check_velocity(6, 21, LIMITS)
    assert [_result(c) for c in over] == [
        (ReasonCode.VELOCITY_COLLECTOR, HOLD),
        (ReasonCode.VELOCITY_SHOP, HOLD),
    ]


def test_old_photo_is_held_and_a_missing_time_only_warns() -> None:
    fresh = check_photo_age(NOON - timedelta(minutes=15), NOON, LIMITS)
    old = check_photo_age(NOON - timedelta(hours=2), NOON, LIMITS)
    future = check_photo_age(NOON + timedelta(minutes=16), NOON, LIMITS)
    assert _result(fresh) == (ReasonCode.EXIF_TIME_SKEW, PASS)
    assert _result(old) == _result(future) == (ReasonCode.EXIF_TIME_SKEW, HOLD)
    assert (old.value, old.threshold) == ("120 min", "15 min")
    assert _result(check_photo_age(None, NOON, LIMITS)) == (ReasonCode.EXIF_MISSING, WARN)


def test_camera_time_without_a_zone_is_dhaka_time() -> None:
    noon_on_the_phone = datetime(2026, 12, 16, 12, 0)  # noqa: DTZ001
    assert not check_photo_age(noon_on_the_phone, NOON, LIMITS).is_raised


def test_the_day_starts_at_midnight_in_dhaka() -> None:
    one_am_in_dhaka = datetime(2026, 12, 15, 19, 0, tzinfo=UTC)
    assert day_start(one_am_in_dhaka) == datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
    assert day_start(NOON) == datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
