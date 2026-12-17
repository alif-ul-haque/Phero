"""The guards that decide whether text of a language model may be shown (FR-QA-02)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from phero.domain.services.answer_guards import (
    Fact,
    check_draft,
    find_citations,
    find_numbers,
    stray_numbers,
)
from phero.domain.services.privacy import mask_personal_data

FACTS = (
    Fact("collected_kg_flexible", "1234.567", "kg"),
    Fact("progress_pct_flexible", "99.6", "pct"),
    Fact("remaining_kg_flexible", "0.2", "kg"),
    Fact("dropoffs_count", "48", "count"),
    Fact("month", "2026-12", "text"),
)
CLAUSES = {
    "EPR-11": "Collect at least 15% and recycle at least 7.5% in the first two years.",
    "EPR-12": "৩ থেকে ৫ নম্বর বছরে ন্যূনতম ৩০% সংগ্রহ এবং ১৫% পুনর্ব্যবহার।",
}


def stray(draft: str) -> list[str]:
    return stray_numbers(draft, facts=FACTS, texts=CLAUSES.values())


@pytest.mark.parametrize(
    "draft",
    [
        "You collected 1,234.567 kg.",
        "You collected 1234.57 kg, about 1,235 kg.",
        "আপনারা ১,২৩৪.৫৭ কেজি সংগ্রহ করেছেন।",
        "The target is 15 percent, later 30%.",
        "লক্ষ্যমাত্রা ৭ দশমিক ৫ শতাংশ।",
        "You are at 99.6% after 48 drop-offs in 2026.",
        "In the first two years the rule is 15% [EPR-11].",
        "দুই বছরে ১৫%।",
        "One of your shops is doing well.",
        "এটি সঠিক নয়।",
        "লক্ষ্যমাত্রা পূরণ হয়নি।",
    ],
)
def test_numbers_from_the_facts_pass(draft: str) -> None:
    assert stray(draft) == []


@pytest.mark.parametrize(
    ("draft", "wrong"),
    [
        ("You collected 1,300 kg.", "1,300"),
        ("You collected 15 kg.", "15"),  # 15 is a percentage, not kg
        ("The target is 48%.", "48"),
        ("আপনারা ৫০০ কেজি সংগ্রহ করেছেন।", "500"),
        ("You reached 100% of the target.", "100"),  # 99.6% is not done
        ("You still need 0 kg.", "0"),  # 0.2 kg is not nothing
        ("The target is fifty percent.", "fifty"),
        ("You are halfway there.", "halfway"),
        ("You collected double the target.", "double"),
        ("আপনারা পঞ্চাশ শতাংশ করেছেন।", "পঞ্চাশ"),
        ("You collected 1234.567 tonnes.", "1234.567"),
        ("You collected 48 thousand kg.", "48"),
        ("৯৯ হাজার কেজি", "99"),
        ("You reached two-thirds of it.", "two-thirds"),
        ("দুই-তৃতীয়াংশ হয়েছে।", "দুই-তৃতীয়াংশ"),
        ("You collected 2 times more.", "2"),
        ("আপনারা দ্বিগুণ সংগ্রহ করেছেন।", "দ্বিগুণ"),
    ],
)
def test_numbers_from_nowhere_are_found(draft: str, wrong: str) -> None:
    assert wrong in stray(draft)


def test_a_fraction_passes_when_a_clause_has_the_same_fraction() -> None:
    clause = "A company that met at least two-thirds of its target may buy credits."
    assert stray_numbers("You need two-thirds first.", facts=[], texts=[clause]) == []
    assert stray_numbers("দুই-তৃতীয়াংশ লাগবে।", facts=[], texts=[clause]) == []


def test_citations_are_not_numbers() -> None:
    draft = "See [EPR-11, EPR-12] and [EPR-১১]."
    assert find_citations(draft) == ["EPR-11", "EPR-12"]
    draft = "See EPR-10(1), [EPR-১০(২)], [EPR-2(ক)(16)] and [EPR-চ]. EPR-চলে is a word."
    assert find_citations(draft) == ["EPR-10(1)", "EPR-10(2)", "EPR-2(ক)(16)", "EPR-চ"]
    assert find_numbers(draft) == []
    assert find_numbers(draft) == []


@given(st.decimals(min_value=0, max_value=10**7, places=3), st.integers(0, 3))
def test_a_rounded_fact_always_passes_unless_it_becomes_zero(value: Decimal, places: int) -> None:
    written = round(value, places)
    draft = f"You collected {written:,} kg."
    facts = [Fact("collected_kg", str(value), "kg")]
    half_up = written == value.quantize(Decimal(1).scaleb(-places), rounding="ROUND_HALF_UP")
    if half_up and (written != 0 or value == 0):
        assert stray_numbers(draft, facts=facts, texts=[]) == []


def test_a_draft_needs_the_right_language_and_a_known_citation() -> None:
    def check(draft: str, *, lang: str = "en", citation_needed: bool = True) -> tuple[bool, ...]:
        report = check_draft(
            draft, facts=FACTS, clauses=CLAUSES, citation_needed=citation_needed, lang=lang
        )
        return report.ok, report.numbers_ok, report.citations_ok

    assert check("Collect 15% [EPR-11].") == (True, True, True)
    assert check("Collect 15%.") == (False, True, False)
    assert check("Collect 15%.", citation_needed=False) == (True, True, True)
    assert check("Collect 15% [EPR-99].") == (False, True, False)
    assert check("Collect 15% [EPR-11].", lang="bn") == (False, True, True)
    assert check("১৫% সংগ্রহ করতে হবে [EPR-11]।", lang="bn") == (True, True, True)
    for slip in ("نعم", "是"):
        assert check(f"{slip} ১৫% সংগ্রহ করতে হবে [EPR-11]।", lang="bn") == (False, True, True)
    assert check("  ", citation_needed=False)[0] is False


def test_personal_data_is_masked_and_amounts_stay() -> None:
    text = (
        "Call +880 1712-344521 or ০১৭১২৩৪৪৫২১, a.b@mail.com, NID 1234567890: 12,345.678 kg in 2026"
    )
    assert mask_personal_data(text) == (
        "Call [number] or [number], [email], NID [number]: 12,345.678 kg in 2026"
    )


@pytest.mark.parametrize(
    ("draft", "lang", "wrong"),
    [
        ("You have already met your target.", "en", True),
        ("You collected 48 bags, surpassing the target.", "en", True),
        ("আপনারা লক্ষ্যমাত্রা পূরণ করেছেন।", "bn", True),
        ("You have not reached your target yet.", "en", False),
        ("You need more to meet the target.", "en", False),
        ("If you have met the target, you can sell credits.", "en", False),
        ("লক্ষ্যমাত্রা এখনো পূরণ হয়নি।", "bn", False),
    ],
)
def test_success_may_not_be_claimed_below_100_percent(draft: str, lang: str, wrong: bool) -> None:
    def claims(progress: str) -> bool:
        facts = [Fact("progress_pct_rigid", progress, "pct"), Fact("bags", "48", "count")]
        report = check_draft(draft, facts=facts, clauses={}, citation_needed=False, lang=lang)
        return report.false_success

    assert claims("99.9") is wrong
    assert claims("100") is False
