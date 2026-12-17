"""Reads the plan of the language model, and makes one with rules when there is no model."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, replace
from typing import Any, Literal

from phero.domain.services.answer_guards import plain_digits
from phero.domain.values import EprCategory
from phero.infrastructure.ai.tools.epr_facts import MAX_EPR_YEAR

type Topic = Literal["rule", "progress", "report", "off_topic"]
type ToolName = Literal["search_clauses", "get_progress", "ledger_summary"]

MAX_CALLS = 4
_MAX_QUERY = 200


@dataclass(frozen=True, slots=True)
class ToolCall:
    """One read-only lookup. There is no field for a company on purpose."""

    tool: ToolName
    query: str | None = None
    year: int | None = None
    category: EprCategory | None = None
    month: str | None = None


@dataclass(frozen=True, slots=True)
class Plan:
    """What the question is about and what to look up."""

    topic: Topic
    calls: tuple[ToolCall, ...] = ()


PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "enum": ["rule", "progress", "report", "off_topic"]},
        "tool_calls": {
            "type": "array",
            "maxItems": MAX_CALLS,
            "items": {
                "type": "object",
                "properties": {
                    "tool": {
                        "type": "string",
                        "enum": ["search_clauses", "get_progress", "ledger_summary"],
                    },
                    "query": {"type": "string"},
                    "year": {"type": "integer"},
                    "category": {
                        "type": "string",
                        "enum": [category.value for category in EprCategory],
                    },
                    "month": {"type": "string"},
                },
                "required": ["tool"],
            },
        },
    },
    "required": ["topic", "tool_calls"],
}


def read_plan(text: str, *, question: str) -> Plan | None:
    """Turn the model's JSON into a plan. Anything unexpected is dropped; None if unreadable."""
    try:
        data = json.loads(text)
        topic = data["topic"]
        raw_calls = data.get("tool_calls") or []
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    if topic not in ("rule", "progress", "report", "off_topic") or not isinstance(raw_calls, list):
        return None
    if topic == "off_topic":
        # A small model sends some EPR questions away. A word that only fits our subject wins.
        return plan_by_rules(question) if _is_surely_ours(question) else Plan("off_topic")
    calls = [call for raw in raw_calls if (call := _read_call(raw)) is not None]
    return _complete(Plan(topic, tuple(calls)), question)


def _read_call(raw: Any) -> ToolCall | None:
    if not isinstance(raw, dict):
        return None
    tool = raw.get("tool")
    if tool not in ("search_clauses", "get_progress", "ledger_summary"):
        return None
    query, year, month = raw.get("query"), raw.get("year"), raw.get("month")
    category = raw.get("category")
    good_year = isinstance(year, int) and not isinstance(year, bool) and 1 <= year <= MAX_EPR_YEAR
    return ToolCall(
        tool=tool,
        query=query[:_MAX_QUERY] if isinstance(query, str) and query.strip() else None,
        year=year if good_year else None,
        category=EprCategory(category) if category in {c.value for c in EprCategory} else None,
        month=month if isinstance(month, str) else None,
    )


def _complete(plan: Plan, question: str) -> Plan:
    """Add what a small model often forgets. Looking up too much costs nothing.

    The clauses are always searched with the question itself, and everything the keyword rules
    would look up is looked up too. A category or year only counts when the question names it: a
    wrong year means a wrong target, and a wrong category hides the figures.
    """
    year = named_year(question)
    by_rules = plan_by_rules(question)
    sure = next((call for call in by_rules.calls if call.tool == "get_progress"), None)
    calls: list[ToolCall] = []
    for call in plan.calls:
        if call.tool == "get_progress":
            call = replace(call, year=year, category=sure.category if sure else None)
        calls.append(call)
    needed = [ToolCall("search_clauses", query=question[:_MAX_QUERY]), *by_rules.calls]
    if plan.topic != "rule":
        needed.append(ToolCall("get_progress", year=year))
    for call in needed:
        if not any(call.tool == have.tool for have in calls):
            calls.append(call)
    return Plan(plan.topic, tuple(dict.fromkeys(calls)))


# --- Rules for when no language model can be reached ------------------------------------------

_RULE_WORDS = (
    "guideline|legal|gazette|target|recycl|collect|regist|report|credit|categor|"
    "plastic|sachet|mini-?pack|packag|bottle|styrofoam|diaper|producer|importer|export|"
    "brand owner|penalt|audit|inspect|deadline|pyrolysis|energy|city corporation|"
    "municipal|fund|oblig|department of environment|enterprise|waste|scheme|enlist|"
    "ইপিআর|নির্দেশিকা|আইন|নিয়ম|গেজেট|লক্ষ্যমাত্রা|পুনর্ব্যবহার|রিসাইকেল|সংগ্রহ|নিবন্ধন|"
    "প্রতিবেদন|রিপোর্ট|ক্রেডিট|শ্রেণি|ক্যাটাগরি|প্লাস্টিক|স্যাশে|মিনিপ্যাক|প্যাকেট|বোতল|"
    "ডায়াপার|উৎপাদক|আমদানি|রপ্তানি|শাস্তি|জরিমানা|নিরীক্ষা|পরিদর্শন|সিটি কর্পোরেশন|তহবিল|পিআরও|পরিবেশ অধিদপ্তর|"
    "শিল্পপ্রতিষ্ঠান|বর্জ্য|স্কিম|তালিকাভুক্ত|কর্মপরিকল্পনা"
)
_WHOLE_RULE_WORDS = r"epr|rules?|laws?|pro|pros|fines?|eps|doe"
# Words that hardly anyone uses for another subject.
_SURE_WORDS = "recycl|plastic waste|pyrolysis|ইপিআর|নির্দেশিকা|পুনঃচক্রায়ন|প্লাস্টিক বর্জ্য|বর্জ্য সংগ্রহ|পিআরও"
_WHOLE_SURE_WORDS = r"epr|pros?|obligated"
_OWN_WORDS = r"we|our|us|my|আমরা|আমাদের|আমার"
_FIGURE_WORDS = (
    "track|progress|so far|how far|how much|how many|kg|status|collected|behind|reach|"
    "অগ্রগতি|কতটুকু|কত কেজি|কেজি|এগিয়ে|পিছিয়ে|অবস্থা|সংগ্রহ করেছি|পূরণ"
)
_MONTH_WORDS = "month|মাস"
_CATEGORY_WORDS: tuple[tuple[EprCategory, str], ...] = (
    (EprCategory.FLEXIBLE, "flexible|sachet|mini-?pack|pouch|ফ্লেক্সিবল|নমনীয়|স্যাশে|মিনিপ্যাক"),
    (EprCategory.RIGID, "rigid|bottle|jar|রিজিড|শক্ত|বোতল"),
    (EprCategory.EPS, "eps|styrofoam|স্টাইরোফোম|ইপিএস"),
    (EprCategory.SINGLE_USE, "single[- ]use|একবার ব্যবহার"),
)
_YEAR = re.compile(
    unicodedata.normalize("NFC", r"\byear\s+(\d{1,2})\b|(?<!\d)(\d{1,2})\s*(?:ম|য়|র্থ|নম্বর)?\s*বছর")
)
_ORDINALS = ("first|প্রথম", "second|দ্বিতীয়", "third|তৃতীয়", "fourth|চতুর্থ", "fifth|পঞ্চম")
_MONTH = re.compile(r"\b20\d\d-(?:0[1-9]|1[0-2])\b")


def _has(words: str, text: str) -> bool:
    """English words match from their start, Bangla words anywhere, because of their endings."""
    words = unicodedata.normalize("NFC", words)
    return any(
        re.search(rf"\b{word}" if word[0].isascii() else word, text) for word in words.split("|")
    )


def _has_whole(words: str, text: str) -> bool:
    words = unicodedata.normalize("NFC", words)
    return any(re.search(rf"(?<!\w){word}(?!\w)", text) for word in words.split("|"))


def _is_surely_ours(question: str) -> bool:
    text = plain_digits(question).casefold()
    return _has(_SURE_WORDS, text) or _has_whole(_WHOLE_SURE_WORDS, text)


def named_year(question: str) -> int | None:
    """The EPR year in the question: "year 4", "the fourth year", "৪র্থ বছরে", "চতুর্থ বছরে"."""
    text = plain_digits(question).casefold()
    found = _YEAR.search(text)
    if found:
        year = int(found.group(1) or found.group(2))
        return year if 1 <= year <= MAX_EPR_YEAR else None
    for year, words in enumerate(_ORDINALS, 1):
        if re.search(rf"(?:{unicodedata.normalize('NFC', words)})\s+(?:epr\s+)?(?:year|বছর)", text):
            return year
    return None


def plan_by_rules(question: str) -> Plan:
    """A simple plan from keywords. A question without any known word is off topic."""
    text = plain_digits(question).casefold()
    own_figures = _has_whole(_OWN_WORDS, text) and _has(_FIGURE_WORDS, text)
    about_rules = _has(_RULE_WORDS, text) or _has_whole(_WHOLE_RULE_WORDS, text)
    if not own_figures and not about_rules:
        return Plan("off_topic")

    search = ToolCall("search_clauses", query=question[:_MAX_QUERY])
    if not own_figures:
        return Plan("rule", (search,))

    category = next((c for c, words in _CATEGORY_WORDS if _has(words, text)), None)
    calls = [ToolCall("get_progress", year=named_year(question), category=category), search]
    month = _MONTH.search(text)
    if month or _has(_MONTH_WORDS, text):
        calls.append(ToolCall("ledger_summary", month=month.group() if month else None))
    return Plan("progress", tuple(calls))
