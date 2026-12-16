"""Weight split and weight plausibility (BR-06, BR-13, FR-BRD-03, FR-INT-05)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid5

import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

from phero.domain.model.verification import CLASS_EPR_CATEGORY, CheckOutcome, DetectorClass
from phero.domain.services.attribution import (
    MatItem,
    SkuWeight,
    WeightTable,
    expected_kg,
    split_weight,
    unattributed_item_ratio,
)
from phero.domain.services.plausibility import PlausibilityLimits, check_plausibility
from phero.domain.values import EprCategory, Kg

LABELMAP = Path(__file__).parents[3] / "ml" / "configs" / "labelmap.yaml"
# The mockup rounds to one decimal (0.05) and we store two (0.01).
SHOWN_TO_ONE_DECIMAL = Decimal("0.06")
LIMITS = PlausibilityLimits(Decimal("0.6"), Decimal("1.8"), Decimal("1.5"))


def _id(name: str) -> UUID:
    return uuid5(UUID(int=0), name)


def _sku(brand: str, cls: DetectorClass, grams: str, *, pack: str = "std") -> SkuWeight:
    return SkuWeight(
        _id(f"{brand}:{pack}"), _id(brand), cls, CLASS_EPR_CATEGORY[cls], Decimal(grams)
    )


def _labelmap_fallbacks() -> dict[DetectorClass, Decimal]:
    classes = yaml.safe_load(LABELMAP.read_text(encoding="utf-8"))["classes"]
    return {DetectorClass(c["name"]): Decimal(c["fallback_unit_weight_g"]) for c in classes}


def test_labelmap_matches_the_domain_classes() -> None:
    classes = yaml.safe_load(LABELMAP.read_text(encoding="utf-8"))["classes"]
    assert [c["id"] for c in classes] == list(range(6))
    assert {DetectorClass(c["name"]): EprCategory(c["epr_category"]) for c in classes} == dict(
        CLASS_EPR_CATEGORY
    )


def test_split_reproduces_the_round1_sample_dropoff() -> None:
    """Same 24 items, weights and percentages as mockup/src/data/sample.ts (D-1043)."""
    sachet, bottle = DetectorClass.SACHET_PACKET, DetectorClass.PET_BOTTLE
    brands = {
        "shonali": (sachet, "2.1", 5, "11.0"),
        "mukta": (sachet, "4.5", 3, "14.1"),
        "crispo": (sachet, "3.2", 3, "10.1"),
        "chaghor": (sachet, "2.0", 2, "4.2"),
        "noodlo": (sachet, "4.0", 2, "8.4"),
        "moshla": (sachet, "2.4", 1, "2.5"),
        "jhorna": (bottle, "18", 1, "18.8"),
    }
    table = WeightTable(
        [_sku(name, cls, grams) for name, (cls, grams, _, _) in brands.items()],
        fallback_g=_labelmap_fallbacks(),
    )
    items = [
        table.item(cls, _id(n)) for n, (cls, _, count, _) in brands.items() for _ in range(count)
    ]
    # The mockup weighs its unknown sachet at a flat 3.0 g instead of the class median.
    items.append(MatItem(None, None, EprCategory.FLEXIBLE, Decimal("3.0")))
    items += [table.item(DetectorClass.POLYTHENE_FILM, None)] * 4
    items += [
        table.item(DetectorClass.CUP_CONTAINER, None),
        table.item(DetectorClass.STRAW_CUTLERY, None),
    ]

    assert len(items) == 24
    assert expected_kg(items) == Decimal("0.0955")
    shares = split_weight(Kg(Decimal("2.8")), items)

    for name, (_, _, count, pct) in brands.items():
        share = next(s for s in shares if s.brand_id == _id(name))
        assert share.items == count
        assert abs(share.share_pct - Decimal(pct)) <= SHOWN_TO_ONE_DECIMAL
    unattributed = [s for s in shares if s.brand_id is None]
    unattributed_pct = sum(s.share_pct for s in unattributed)
    assert abs(unattributed_pct - Decimal("30.9")) <= SHOWN_TO_ONE_DECIMAL
    assert sum(s.kg.value for s in shares) == Decimal("2.800")


def test_unknown_brand_uses_the_class_median_and_is_never_credited() -> None:
    cls = DetectorClass.SACHET_PACKET
    table = WeightTable(
        [_sku("a", cls, "2"), _sku("b", cls, "3"), _sku("c", cls, "10")],
        fallback_g=_labelmap_fallbacks(),
    )
    unknown = table.item(cls, None)
    assert (unknown.brand_id, unknown.unit_weight_g) == (None, Decimal("3"))

    share = split_weight(Kg(Decimal("1")), [unknown])[0]
    assert share.brand_id is None


def test_brand_with_two_packs_keeps_the_brand_but_names_no_sku() -> None:
    cls = DetectorClass.SACHET_PACKET
    table = WeightTable(
        [_sku("a", cls, "2", pack="small"), _sku("a", cls, "4", pack="big")],
        fallback_g=_labelmap_fallbacks(),
    )
    item = table.item(cls, _id("a"))
    assert (item.brand_id, item.sku_id, item.unit_weight_g) == (_id("a"), None, Decimal("3"))


def test_no_items_leaves_the_whole_weight_unattributed() -> None:
    shares = split_weight(Kg(Decimal("2.8")), [])
    assert [(s.brand_id, s.kg.value) for s in shares] == [(None, Decimal("2.800"))]
    assert unattributed_item_ratio([]) == 1


_items = st.lists(
    st.builds(
        MatItem,
        brand_id=st.sampled_from([None, _id("a"), _id("b"), _id("c")]),
        sku_id=st.none(),
        epr_category=st.sampled_from(list(EprCategory)),
        unit_weight_g=st.decimals("0.1", "60", places=2),
    ),
    min_size=1,
    max_size=60,
)


@given(kg=st.decimals("0.05", "50", places=3), items=_items)
def test_shares_always_add_up_exactly(kg: Decimal, items: list[MatItem]) -> None:
    shares = split_weight(Kg(kg), items)
    assert sum(s.kg.value for s in shares) == kg
    assert sum(s.share_pct for s in shares) == Decimal("100.00")
    assert sum(s.items for s in shares) == len(items)
    assert all(s.kg.value >= 0 and s.share_pct >= 0 for s in shares)
    keys = [(s.brand_id, s.epr_category) for s in shares]
    assert len(keys) == len(set(keys))


@pytest.mark.parametrize(
    ("typed", "expected", "outcome"),
    [
        ("0.120", "0.100", CheckOutcome.PASS),  # slightly wet: ratio 1.2
        ("0.060", "0.100", CheckOutcome.PASS),  # exactly the lower limit
        ("0.180", "0.100", CheckOutcome.PASS),  # exactly the upper limit
        ("0.181", "0.100", CheckOutcome.HOLD),
        ("0.059", "0.100", CheckOutcome.HOLD),
        ("25.000", "0.100", CheckOutcome.HOLD),  # AT-04: 25 kg typed for a small bag
        ("1.000", "0", CheckOutcome.HOLD),
    ],
)
def test_plausibility_limits(typed: str, expected: str, outcome: CheckOutcome) -> None:
    check = check_plausibility(
        Kg(Decimal(typed)), Decimal(expected), all_items_on_mat=True, limits=LIMITS
    )
    assert check is not None
    assert check.outcome is outcome


def test_plausibility_is_skipped_when_the_mat_shows_only_a_sample() -> None:
    def check(typed: str) -> object:
        return check_plausibility(
            Kg(Decimal(typed)), Decimal("0.1"), all_items_on_mat=False, limits=LIMITS
        )

    assert check("1.501") is None
    assert check("1.500") is not None  # small batches count as fully on the mat
