"""Answers without a language model start with the sentence that answers the question."""

from __future__ import annotations

from phero.application.ports.assistant import Clause
from phero.infrastructure.ai.agent.epr.texts import answer_from_data

CREDIT = Clause(
    ref="EPR-10(2)",
    lang="en",
    heading="Targets",
    text="Waste collected above the target may be sold as plastic credit. Credit fills the rest.",
)
TARGET = Clause(
    ref="EPR-10(1)",
    lang="en",
    heading="Targets",
    text=(
        "Entities must reach these rates: years 1 to 2: minimum collection target 15%; "
        "years 3 to 5: minimum collection target 30%. However, waste collected by local "
        "government bodies (city corporations, municipalities) may not be included."
    ),
)


def test_the_sentence_that_answers_the_question_comes_first() -> None:
    question = "Do city-corporation collections count toward our target?"
    lines = answer_from_data((), (CREDIT, TARGET), "en", question=question).split("\n")

    assert lines[0].startswith("However, waste collected by local government bodies")
    assert lines[0].endswith("[EPR-10(1)]")
    assert lines[1].startswith("Entities must reach")  # the whole clause follows
    assert len(lines) == 3


def test_several_good_sentences_of_one_clause_only_move_the_clause_up() -> None:
    question = "What is our collection target?"
    lines = answer_from_data((), (CREDIT, TARGET), "en", question=question).split("\n")

    assert [line.rsplit(" ", 1)[1] for line in lines] == ["[EPR-10(1)]", "[EPR-10(2)]"]


def test_the_order_stays_when_nothing_fits_better() -> None:
    lines = answer_from_data((), (CREDIT, TARGET), "en", question="Is it raining?").split("\n")

    assert [line.rsplit(" ", 1)[1] for line in lines] == ["[EPR-10(2)]", "[EPR-10(1)]"]
