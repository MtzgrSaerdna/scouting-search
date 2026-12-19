from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path

import pytest
from fake_language_model import USAGE, FakeLanguageModel

from scouting_search.application.language_model import (
    BudgetSpent,
    InvalidAnswer,
    LanguageModelUnavailable,
    Request,
)
from scouting_search.infrastructure.budget import CappedLanguageModel
from scouting_search.infrastructure.saved_answers import AnswerSavingLanguageModel


@dataclass(frozen=True)
class Animal:
    name: str
    legs: tuple[int, ...]


REQUEST = Request("Describe it.", "Grüße, dog", Animal, 100)
DOG = Animal("dög", (1, 2))


def test_an_answer_is_paid_for_once_even_after_a_restart(tmp_path: Path) -> None:
    model = FakeLanguageModel([DOG])
    first = AnswerSavingLanguageModel(model, tmp_path).ask(REQUEST)

    second = AnswerSavingLanguageModel(model, tmp_path).ask(REQUEST)

    assert first == second
    assert second.value == DOG
    assert second.usage == USAGE
    assert len(model.requests) == 1


@pytest.mark.parametrize(
    "other",
    [
        replace(REQUEST, instructions="Other"),
        replace(REQUEST, content="Other"),
        replace(REQUEST, max_output_tokens=101),
    ],
)
def test_a_changed_request_is_asked_again(tmp_path: Path, other: Request[Animal]) -> None:
    model = FakeLanguageModel([DOG])
    saving = AnswerSavingLanguageModel(model, tmp_path)
    saving.ask(REQUEST)

    saving.ask(other)

    assert len(model.requests) == 2


def test_another_model_is_asked_again(tmp_path: Path) -> None:
    AnswerSavingLanguageModel(FakeLanguageModel([DOG]), tmp_path).ask(REQUEST)
    other = FakeLanguageModel([DOG], name="other")

    AnswerSavingLanguageModel(other, tmp_path).ask(REQUEST)

    assert len(other.requests) == 1


def test_an_unusable_answer_is_kept_too_because_it_is_part_of_the_result(tmp_path: Path) -> None:
    model = FakeLanguageModel([InvalidAnswer("Too long", USAGE), DOG])
    saving = AnswerSavingLanguageModel(model, tmp_path)

    for _ in range(2):
        with pytest.raises(InvalidAnswer, match="Too long") as raised:
            saving.ask(REQUEST)
        assert raised.value.usage == USAGE
    assert len(model.requests) == 1


def test_an_unavailable_model_is_asked_again(tmp_path: Path) -> None:
    saving = AnswerSavingLanguageModel(
        FakeLanguageModel([LanguageModelUnavailable("Down"), DOG]), tmp_path
    )

    with pytest.raises(LanguageModelUnavailable):
        saving.ask(REQUEST)
    assert saving.ask(REQUEST).value == DOG


def test_nothing_is_sent_that_could_exceed_the_cap() -> None:
    model = FakeLanguageModel([DOG])  # costs 0.01, and at most 0.02
    capped = CappedLanguageModel(model, Decimal("0.035"))

    capped.ask(REQUEST)
    capped.ask(REQUEST)
    with pytest.raises(BudgetSpent, match=r"0\.02.*0\.035"):
        capped.ask(REQUEST)

    assert len(model.requests) == 2
    assert capped.spent_usd == Decimal("0.02")


@pytest.mark.parametrize(
    ("error", "spent"),
    [
        (InvalidAnswer("Wrong", USAGE), "0.01"),
        (LanguageModelUnavailable("Timeout", possibly_billed=True), "0.02"),
        (LanguageModelUnavailable("Refused"), "0"),
    ],
)
def test_failures_count_as_far_as_they_may_have_been_billed(error: Exception, spent: str) -> None:
    capped = CappedLanguageModel(FakeLanguageModel([error]), Decimal(1))

    with pytest.raises(type(error)):
        capped.ask(REQUEST)

    assert capped.spent_usd == Decimal(spent)
