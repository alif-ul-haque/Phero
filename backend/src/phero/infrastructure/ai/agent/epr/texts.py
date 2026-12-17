"""Answers written without a language model, in Bangla and English."""

from __future__ import annotations

from collections.abc import Sequence

from phero.application.ports.assistant import Clause, Lang
from phero.domain.services.answer_guards import Fact
from phero.domain.values import EprCategory

REFUSAL: dict[Lang, str] = {
    "en": (
        "I can only help with the Bangladesh EPR guideline for plastic waste and with your own "
        "company's collection figures. Please ask me about one of these."
    ),
    "bn": (
        "আমি শুধু বাংলাদেশের প্লাস্টিক বর্জ্যের ইপিআর নির্দেশিকা এবং আপনার নিজের কোম্পানির "
        "সংগ্রহের হিসাব নিয়ে সাহায্য করতে পারি। অনুগ্রহ করে এই বিষয়ে প্রশ্ন করুন।"
    ),
}
NOT_FOUND: dict[Lang, str] = {
    "en": "This is not in the guideline clauses we have, so I cannot answer it safely.",
    "bn": "আমাদের কাছে থাকা নির্দেশিকার নোটে এর উত্তর নেই, তাই নিশ্চিতভাবে বলতে পারছি না।",
}
_CLOSEST: dict[Lang, str] = {"en": "The closest clause is", "bn": "সবচেয়ে কাছের অনুচ্ছেদ"}
_CATEGORY: dict[Lang, dict[EprCategory, str]] = {
    "en": {
        EprCategory.RIGID: "Rigid plastic",
        EprCategory.FLEXIBLE: "Flexible plastic",
        EprCategory.EPS: "EPS (styrofoam)",
        EprCategory.SINGLE_USE: "Single-use plastic",
        EprCategory.OTHER: "Other plastic",
    },
    "bn": {
        EprCategory.RIGID: "শক্ত (রিজিড) প্লাস্টিক",
        EprCategory.FLEXIBLE: "নমনীয় (ফ্লেক্সিবল) প্লাস্টিক",
        EprCategory.EPS: "ইপিএস (স্টাইরোফোম)",
        EprCategory.SINGLE_USE: "একবার ব্যবহারযোগ্য প্লাস্টিক",
        EprCategory.OTHER: "অন্যান্য প্লাস্টিক",
    },
}


def not_found(clauses: Sequence[Clause], lang: Lang) -> str:
    """Says that the clauses have no answer, and names the closest one."""
    if not clauses:
        return NOT_FOUND[lang]
    closest = f"{_CLOSEST[lang]}: {clauses[0].heading} [{clauses[0].ref}]"
    return f"{NOT_FOUND[lang]} {closest}{'।' if lang == 'bn' else '.'}"


def answer_from_data(facts: Sequence[Fact], clauses: Sequence[Clause], lang: Lang) -> str:
    """The facts and the best clauses as plain sentences. It always passes the guards."""
    lines = [*_progress(facts, lang), *_months(facts, lang)]
    # With figures one clause is enough; without them the clauses are the answer.
    shown = clauses[:1] if lines else clauses[:2]
    lines += [f"{clause.text} [{clause.ref}]" for clause in shown]
    return "\n".join(lines) if lines else NOT_FOUND[lang]


def _progress(facts: Sequence[Fact], lang: Lang) -> list[str]:
    values = {fact.name: fact.value for fact in facts}
    lines = []
    for category, label in _CATEGORY[lang].items():
        collected = values.get(f"collected_kg_{category.value}")
        target = values.get(f"target_kg_{category.value}")
        if collected is None:
            continue
        if target is not None:
            progress = values[f"progress_pct_{category.value}"]
            missing = values[f"still_needed_kg_{category.value}"]
            lines.append(
                f"{label}: {collected} kg collected of the {target} kg target, which is "
                f"{progress}%. Still needed: {missing} kg."
                if lang == "en"
                else f"{label}: {target} কেজি লক্ষ্যমাত্রার মধ্যে {collected} কেজি সংগ্রহ হয়েছে, "
                f"অর্থাৎ {progress}%। আরও লাগবে {missing} কেজি।"
            )
        elif collected != "0":
            lines.append(
                f"{label}: {collected} kg collected. No target is recorded."
                if lang == "en"
                else f"{label}: {collected} কেজি সংগ্রহ হয়েছে। কোনো লক্ষ্যমাত্রা দেওয়া নেই।"
            )
    if not lines and any(name.startswith("collect_target_pct_") for name in values):
        lines.append(
            "No collected plastic and no target are recorded for your company yet."
            if lang == "en"
            else "আপনার কোম্পানির জন্য এখনো কোনো সংগ্রহ বা লক্ষ্যমাত্রা রেকর্ড করা নেই।"
        )
    return lines


def _months(facts: Sequence[Fact], lang: Lang) -> list[str]:
    values = {fact.name: fact.value for fact in facts}
    lines = []
    for name, count in values.items():
        if not name.startswith("accepted_dropoffs_"):
            continue
        month = name.removeprefix("accepted_dropoffs_")
        kg = values[f"all_categories_collected_kg_{month}"]
        lines.append(
            f"{month}: {kg} kg from {count} accepted drop-offs."
            if lang == "en"
            else f"{month}: {count}টি গৃহীত জমা থেকে {kg} কেজি।"
        )
    return lines
