"""Versioned prompts for the EPR assistant. The drop-off agent uses no prompts.

A changed prompt gets a new file (`answer.v2.md`), so old results stay explainable.
"""

from __future__ import annotations

from functools import cache
from importlib.resources import files


@cache
def load_prompt(name: str) -> str:
    """Text of `<name>.md`, for example `answer.v1`."""
    return files(__name__).joinpath(f"{name}.md").read_text(encoding="utf-8").strip()
