"""Guards for text written by a language model: numbers and citations (FR-QA-02, FR-EPR-05).

A draft is only shown when every number in it is found in the facts or clauses it was given, and
every citation points to a clause it was given. Whatever the guard cannot read counts as wrong.

A draft may also not say that a target is reached while every progress is below 100%.

What the guards cannot see: a correct number next to the wrong name, such as the kg of rigid plastic
called flexible. The facts are therefore always shown next to the answer.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

type FactUnit = Literal["kg", "pct", "count", "text"]


@dataclass(frozen=True, slots=True)
class Fact:
    """One checked figure from the database that an answer may use."""

    name: str
    value: str
    unit: FactUnit

    @property
    def as_text(self) -> str:
        suffix = {"kg": " kg", "pct": "%"}.get(self.unit, "")
        return f"{self.value}{suffix}"


@dataclass(frozen=True, slots=True)
class Number:
    """A number found in a text. `unit` is what follows it: kg, pct, a scale word or nothing."""

    value: Decimal
    decimals: int
    unit: str | None
    raw: str


_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# Article, sub-article and item of the gazette, or the letter of an annex: EPR-10(1), EPR-চ.
_CITATION = re.compile(r"\bEPR-(\d+(?:\((?:\d+|[ক-হ])\))*|[ক-হ](?!\w))")
_DIGITS = re.compile(r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?")
_SPOKEN_POINT = re.compile(r"(?<=\d)\s*(?:দশমিক|point)\s*(?=\d)")
_UNITS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("pct", re.compile(r"[\s-]*(?:%|per\s?cent|শতাংশ|ভাগ)", re.IGNORECASE)),
    ("kg", re.compile(r"[\s-]*(?:kgs?\b|kilo|কেজি|কিলো)", re.IGNORECASE)),
    ("tonne", re.compile(r"[\s-]*(?:tonnes?\b|tons?\b|mt\b|টন)", re.IGNORECASE)),
    ("gram", re.compile(r"[\s-]*(?:g\b|grams?\b|গ্রাম)", re.IGNORECASE)),
    ("hundred", re.compile(r"[\s-]*(?:hundred|শত?(?=\s|$))", re.IGNORECASE)),
    ("thousand", re.compile(r"[\s-]*(?:k\b|thousand|হাজার)", re.IGNORECASE)),
    ("lakh", re.compile(r"[\s-]*(?:lakhs?|lacs?\b|লাখ|লক্ষ(?!্যমাত্রা|্য))", re.IGNORECASE)),
    ("million", re.compile(r"[\s-]*(?:m\b|million|মিলিয়ন|নিযুত)", re.IGNORECASE)),
    ("times", re.compile(r"[\s-]*(?:times\b|গুণ)", re.IGNORECASE)),
    (
        "fraction",
        re.compile(r"[\s-]*(?:thirds?|quarters?|fifths?|tenths?)\b|-?(?:তৃতীয়|চতুর্থ|পঞ্চম)াংশ"),
    ),
    ("crore", re.compile(r"[\s-]*(?:crores?|কোটি|billion)", re.IGNORECASE)),
)

_ENGLISH_ONES = ["two", "three", "four", "five", "six", "seven", "eight", "nine"]
_ENGLISH_TEENS = [
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_ENGLISH_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
# "One" and the Bangla words for one and nine are left out: they also mean "a" and "is not".
_WORDS: dict[str, Decimal] = {
    **{word: Decimal(n) for n, word in enumerate(_ENGLISH_ONES, 2)},
    **{word: Decimal(n) for n, word in enumerate(_ENGLISH_TEENS, 10)},
    **{word: Decimal(n * 10) for n, word in enumerate(_ENGLISH_TENS, 2)},
    **{
        f"{ten}-{one}": Decimal(t * 10 + o)
        for t, ten in enumerate(_ENGLISH_TENS, 2)
        for o, one in enumerate(["one", *_ENGLISH_ONES], 1)
    },
    "hundred": Decimal(100),
    "thousand": Decimal(1000),
    "দুই": Decimal(2),
    "তিন": Decimal(3),
    "চার": Decimal(4),
    "পাঁচ": Decimal(5),
    "ছয়": Decimal(6),
    "সাত": Decimal(7),
    "আট": Decimal(8),
    "দশ": Decimal(10),
    "বারো": Decimal(12),
    "পনেরো": Decimal(15),
    "পনের": Decimal(15),
    "বিশ": Decimal(20),
    "পঁচিশ": Decimal(25),
    "ত্রিশ": Decimal(30),
    "চল্লিশ": Decimal(40),
    "পঞ্চাশ": Decimal(50),
    "ষাট": Decimal(60),
    "সত্তর": Decimal(70),
    "পঁচাত্তর": Decimal(75),
    "আশি": Decimal(80),
    "নব্বই": Decimal(90),
    "একশ": Decimal(100),
    "একশো": Decimal(100),
}
# Words that compare amounts. They only pass when the same comparison is in the facts.
_COMPARISONS = {
    "half": Decimal("0.5"),
    "halfway": Decimal("0.5"),
    "double": Decimal(2),
    "doubled": Decimal(2),
    "twice": Decimal(2),
    "triple": Decimal(3),
    "tripled": Decimal(3),
    "অর্ধেক": Decimal("0.5"),
    "দ্বিগুণ": Decimal(2),
    "তিনগুণ": Decimal(3),
}
_WORD_VALUES = {unicodedata.normalize("NFC", word): value for word, value in _WORDS.items()}
_COMPARISON_VALUES = {
    unicodedata.normalize("NFC", word): value for word, value in _COMPARISONS.items()
}
_BANGLA_ENDINGS = ("টি", "টা", "টির", "টিতে", "টিই", "জন", "বার", "ই")
_TOKEN = re.compile(r"[^\s,.;:!?()\[\]{}।\"'*_/–—]+")


def plain_digits(text: str) -> str:
    """Normalise the text and write Bangla digits as 0-9."""
    text = unicodedata.normalize("NFC", text).translate(_BANGLA_DIGITS)
    return _SPOKEN_POINT.sub(".", text)


def find_citations(text: str) -> list[str]:
    """Clause refs in the text, each once, in order."""
    refs = (f"EPR-{number}" for number in _CITATION.findall(plain_digits(text)))
    return list(dict.fromkeys(refs))


def find_numbers(text: str) -> list[Number]:
    """Every number in the text, in digits or in words. Clause refs are not numbers."""
    text = _CITATION.sub(" ", plain_digits(text))
    numbers = []
    for match in _DIGITS.finditer(text):
        raw = match.group()
        digits = raw.replace(",", "")
        numbers.append(
            Number(
                value=Decimal(digits),
                decimals=len(digits.partition(".")[2]),
                unit=_unit_after(text, match.end()),
                raw=raw,
            )
        )
    numbers.extend(_number_words(text))
    return numbers


def _unit_after(text: str, position: int) -> str | None:
    for name, pattern in _UNITS:
        if pattern.match(text, position):
            return name
    return None


def _number_words(text: str) -> Iterator[Number]:
    for match in _TOKEN.finditer(text):
        word = match.group().casefold()
        if word in _COMPARISON_VALUES:
            yield Number(_COMPARISON_VALUES[word], 1, "times", match.group())
            continue
        read = _read_word(word)
        if read is not None:
            value, length = read
            unit = _unit_after(text, match.start() + length)
            yield Number(value, 0, unit, match.group())


def _read_word(word: str) -> tuple[Decimal, int] | None:
    """Value of a number word and how many letters it takes up: 3 of "two-thirds"."""
    for ending in ("", *_BANGLA_ENDINGS):
        stem = word.removesuffix(ending) if word.endswith(ending) else ""
        if stem in _WORD_VALUES:
            return _WORD_VALUES[stem], len(word)
    first, dash, _ = word.partition("-")
    return (_WORD_VALUES[first], len(first)) if dash and first in _WORD_VALUES else None


def stray_numbers(draft: str, *, facts: Iterable[Fact], texts: Iterable[str]) -> list[str]:
    """Numbers of the draft that are in none of the facts or texts. Empty means it passed."""
    allowed = [number for text in texts for number in find_numbers(text)]
    for fact in facts:
        # The name can hold a month, as in `accepted_dropoffs_2026-12`.
        allowed.extend([*find_numbers(fact.as_text), *find_numbers(fact.name.replace("_", " "))])
    return list(
        dict.fromkeys(
            number.raw
            for number in find_numbers(draft)
            if not any(_same(number, known) for known in allowed)
        )
    )


def _same(written: Number, known: Number) -> bool:
    if written.unit is not None and written.unit != known.unit:
        return False
    rounded = known.value.quantize(Decimal(1).scaleb(-written.decimals), rounding=ROUND_HALF_UP)
    if rounded != written.value:
        return False
    if written.value == known.value:
        return True
    # Rounding must not turn "a little" into nothing, or "almost there" into done.
    return written.value != 0 and not (known.unit == "pct" and written.value == 100)


def unknown_citations(draft: str, *, known_refs: Iterable[str]) -> list[str]:
    """Refs the draft cites although it never got them. Empty means it passed."""
    known = set(known_refs)
    return [ref for ref in find_citations(draft) if ref not in known]


@dataclass(frozen=True, slots=True)
class GuardReport:
    """Result of all guards for one draft."""

    stray_numbers: tuple[str, ...] = ()
    unknown_refs: tuple[str, ...] = ()
    missing_citation: bool = False
    false_success: bool = False
    law_says: str | None = None  # set when the answer differs from the clauses
    wrong_language: bool = False
    empty: bool = False

    @property
    def numbers_ok(self) -> bool:
        return not self.stray_numbers

    @property
    def citations_ok(self) -> bool:
        return not self.unknown_refs and not self.missing_citation

    @property
    def ok(self) -> bool:
        return (
            self.numbers_ok
            and self.citations_ok
            and not (self.false_success or self.wrong_language or self.empty or self.law_says)
        )


def check_draft(
    draft: str,
    *,
    facts: Sequence[Fact],
    clauses: dict[str, str],
    citation_needed: bool,
    lang: str,
) -> GuardReport:
    """Run all guards. `clauses` maps each ref to its heading and text."""
    return GuardReport(
        stray_numbers=tuple(stray_numbers(draft, facts=facts, texts=clauses.values())),
        unknown_refs=tuple(unknown_citations(draft, known_refs=clauses)),
        missing_citation=citation_needed and not find_citations(draft),
        false_success=_claims_success(draft) and not _any_target_reached(facts),
        wrong_language=not _is_in(lang, draft),
        empty=not draft.strip(),
    )


def _pattern(text: str) -> re.Pattern[str]:
    return re.compile(unicodedata.normalize("NFC", text), re.IGNORECASE)


_SUCCESS = _pattern(
    r"\b(?:have|has|already|'ve)\s+(?:(?:already|now|fully)\s+)*"
    r"(?:met|reached|achieved|completed|fulfilled)\b[^.]*\b(?:target|goal)"
    r"|\b(?:exceed(?:s|ed|ing)|surpass(?:es|ed|ing))\b"
    r"|\btargets? (?:is|are|was|were) (?:met|reached)"
    r"|লক্ষ্যমাত্রা[^।]*(?:পূরণ (?:করেছ|হয়েছ|করে ফেলেছ)|ছাড়িয়ে গ|অর্জন (?:করেছ|হয়েছ))"
)
_NOT_SUCCESS = _pattern(
    r"\b(?:not|never|no|if|when|once|unless|until|any|who|that|which)\b|n't\b|হয়নি|করেননি|যদি|যে "
)
# Latin, Greek and Bangla, and signs such as ².
_KNOWN_LETTER = re.compile("[\u0000-\u03ff\u0980-\u09ff\u1e00-\u2bff]")
_SENTENCE_END = re.compile(r"(?<=[.!?।])\s+")


def _claims_success(draft: str) -> bool:
    """Whether a sentence says that a target is reached. Conditions and denials are fine."""
    sentences = _SENTENCE_END.split(plain_digits(draft))
    return any(_SUCCESS.search(s) and not _NOT_SUCCESS.search(s) for s in sentences)


def _any_target_reached(facts: Iterable[Fact]) -> bool:
    """True as well when there is no progress to compare with."""
    progress = [Decimal(fact.value) for fact in facts if fact.name.startswith("progress_pct")]
    return not progress or max(progress) >= 100


def _is_in(lang: str, text: str) -> bool:
    """Whether most letters belong to the script of the language, and none to a third script.

    Small models sometimes slip in Chinese or Arabic letters.
    """
    if any(char.isalpha() and not _KNOWN_LETTER.match(char) for char in text):
        return False
    bangla = sum("\u0980" <= char <= "\u09ff" for char in text)
    latin = sum(char.isascii() and char.isalpha() for char in _CITATION.sub("", text))
    return bangla >= latin if lang == "bn" else latin >= bangla
