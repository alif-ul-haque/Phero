"""Fraud rules: each compares one measured value with its limit (FR-INT-01..07, BR-03..21).

Every rule returns a result even when all is well, so an admin sees what was checked.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from math import asin, cos, radians, sin, sqrt

from phero.domain.model.verification import CheckResult
from phero.domain.reason_codes import ReasonCode
from phero.domain.values import GeoPoint, Kg

DHAKA_TZ = timezone(timedelta(hours=6))
_EARTH_RADIUS_M = 6_371_000


@dataclass(frozen=True, slots=True)
class IntegrityLimits:
    """Configured thresholds (SRS §7). The daily cap belongs to the collector."""

    phash_block_max: int
    phash_hold_max: int
    gps_radius_m: int
    velocity_collector_day: int
    velocity_shop_hour: int
    exif_max_skew: timedelta
    mat_min_covered: float


def with_zone(moment: datetime | None) -> datetime | None:
    """Phones write the photo time without a time zone. Our shops are in Dhaka."""
    if moment is None or moment.tzinfo is not None:
        return moment
    return moment.replace(tzinfo=DHAKA_TZ)


def day_start(moment: datetime) -> datetime:
    """Midnight in Dhaka of the day that `moment` falls on."""
    return moment.astimezone(DHAKA_TZ).replace(hour=0, minute=0, second=0, microsecond=0)


def distance_m(a: GeoPoint, b: GeoPoint) -> float:
    """Great-circle distance in metres."""
    lat_a, lat_b = radians(a.lat), radians(b.lat)
    half_chord = (
        sin((lat_b - lat_a) / 2) ** 2
        + cos(lat_a) * cos(lat_b) * sin(radians(b.lng - a.lng) / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_M * asin(sqrt(half_chord))


def check_same_photo(earlier_dropoff: str | None) -> CheckResult:
    """The exact same file was used for an earlier drop-off (FR-INT-01)."""
    if earlier_dropoff is None:
        return CheckResult.passed(ReasonCode.DUP_EXACT)
    return CheckResult.raised(ReasonCode.DUP_EXACT, matches=earlier_dropoff)


def check_comparable(covered: float | None, limits: IntegrityLimits) -> CheckResult:
    """The pile can be compared with earlier ones. `covered` is None when no mat was found.

    Two honest photos with one or two items can look the same, so those go to a person.
    """
    if covered is None:
        return CheckResult.raised(ReasonCode.QUALITY_NO_MAT)
    if covered < limits.mat_min_covered:
        return CheckResult.raised(
            ReasonCode.QUALITY_TOO_FEW_ITEMS,
            value=f"{covered:.1%} of the mat",
            threshold=f"{limits.mat_min_covered:.1%}",
        )
    return CheckResult.passed(ReasonCode.QUALITY_NO_MAT)


def check_similar_photo(
    distance: int | None, earlier_dropoff: str | None, limits: IntegrityLimits
) -> CheckResult:
    """The same pile was photographed again (FR-INT-02). 0 means equal, about 32 unrelated."""
    if distance is None:
        return CheckResult.passed(ReasonCode.DUP_NEAR, threshold=limits.phash_hold_max)
    if distance <= limits.phash_block_max:
        return CheckResult.raised(
            ReasonCode.DUP_NEAR,
            value=distance,
            threshold=limits.phash_block_max,
            matches=earlier_dropoff,
        )
    if distance <= limits.phash_hold_max:
        return CheckResult.raised(
            ReasonCode.SIMILAR_PHOTO,
            value=distance,
            threshold=limits.phash_hold_max,
            matches=earlier_dropoff,
        )
    return CheckResult.passed(ReasonCode.DUP_NEAR, value=distance, threshold=limits.phash_hold_max)


def check_gps(metres_from_shop: float | None, limits: IntegrityLimits) -> CheckResult:
    """The photo was sent from the shop (FR-INT-03). No location is only a warning (BR-21)."""
    if metres_from_shop is None:
        return CheckResult.raised(ReasonCode.GPS_MISSING)
    result = CheckResult.raised if metres_from_shop > limits.gps_radius_m else CheckResult.passed
    return result(ReasonCode.GPS_FAR, value=round(metres_from_shop), threshold=limits.gps_radius_m)


def check_daily_cap(kg_today: Decimal, typed_kg: Kg, cap: Kg) -> CheckResult:
    """The collector stays within the daily limit, this drop-off included (FR-INT-04)."""
    total = Kg(kg_today + typed_kg.value)
    result = CheckResult.raised if total.value > cap.value else CheckResult.passed
    return result(ReasonCode.OVER_DAILY_CAP, value=total, threshold=cap)


def check_velocity(
    collector_today: int, shop_last_hour: int, limits: IntegrityLimits
) -> tuple[CheckResult, CheckResult]:
    """Not too many drop-offs in a short time, this one included (FR-INT-06)."""
    return (
        _at_most(ReasonCode.VELOCITY_COLLECTOR, collector_today, limits.velocity_collector_day),
        _at_most(ReasonCode.VELOCITY_SHOP, shop_last_hour, limits.velocity_shop_hour),
    )


def check_photo_age(
    taken_at: datetime | None, received_at: datetime, limits: IntegrityLimits
) -> CheckResult:
    """The photo is fresh, not from the gallery (FR-INT-07). No time is only a warning (BR-21)."""
    if taken_at is None:
        return CheckResult.raised(ReasonCode.EXIF_MISSING)
    if taken_at.tzinfo is None:
        # Cameras store local time without a zone.
        taken_at = taken_at.replace(tzinfo=DHAKA_TZ)
    skew = abs(received_at - taken_at)
    result = CheckResult.raised if skew > limits.exif_max_skew else CheckResult.passed
    return result(
        ReasonCode.EXIF_TIME_SKEW,
        value=f"{round(skew.total_seconds() / 60)} min",
        threshold=f"{round(limits.exif_max_skew.total_seconds() / 60)} min",
    )


def _at_most(code: ReasonCode, count: int, limit: int) -> CheckResult:
    result = CheckResult.raised if count > limit else CheckResult.passed
    return result(code, value=count, threshold=limit)
