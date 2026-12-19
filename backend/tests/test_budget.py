from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import islice
from threading import Event

import pytest
from fake_language_model import USAGE, FakeLanguageModel

from scouting_search.application.language_model import (
    Answer,
    BudgetSpent,
    InvalidAnswer,
    LanguageModelUnavailable,
    Request,
)
from scouting_search.infrastructure.budget import BudgetedLanguageModel

# Asking the fake model can cost $0.02 at most and then costs $0.01. A dollar counts as a euro.
REQUEST = Request("Describe the animal.", "An elephant", str, max_output_tokens=500)


def budgeted(url: str, model: FakeLanguageModel, budget: str) -> BudgetedLanguageModel:
    return BudgetedLanguageModel(model, url, Decimal(budget))


def count_answers(model: BudgetedLanguageModel) -> int:
    for count in range(100):
        try:
            model.ask(REQUEST)
        except BudgetSpent:
            return count
    raise AssertionError("The budget is never spent")


def test_no_request_is_sent_that_could_exceed_the_budget(migrated_database_url: str) -> None:
    model = FakeLanguageModel(["An elephant"])

    # After four answers $0.04 are spent, and another $0.02 would be too much.
    assert count_answers(budgeted(migrated_database_url, model, "0.05")) == 4
    assert len(model.requests) == 4


def test_a_budget_below_the_cost_of_one_request_allows_none(migrated_database_url: str) -> None:
    assert (
        count_answers(budgeted(migrated_database_url, FakeLanguageModel(["An elephant"]), "0.019"))
        == 0
    )


def test_the_budget_survives_a_restart(migrated_database_url: str) -> None:
    model = FakeLanguageModel(["An elephant"])
    count_answers(budgeted(migrated_database_url, model, "0.05"))

    assert count_answers(budgeted(migrated_database_url, model, "0.05")) == 0


@dataclass
class SlowLanguageModel(FakeLanguageModel):
    """Answers only when it is told to."""

    may_answer: Event = field(default_factory=Event)

    def ask[T](self, request: Request[T]) -> Answer[T]:
        answer = super().ask(request)
        assert self.may_answer.wait(timeout=10)
        return answer


def test_simultaneous_requests_cannot_exceed_the_budget_together(
    migrated_database_url: str,
) -> None:
    # $0.05 is enough for two requests in progress, which can cost $0.04.
    model = SlowLanguageModel(["An elephant"])

    with ThreadPoolExecutor(8) as threads:
        requests = [
            threads.submit(budgeted(migrated_database_url, model, "0.05").ask, REQUEST)
            for _ in range(8)
        ]
        refused = list(islice(as_completed(requests, timeout=10), 6))
        model.may_answer.set()

    assert all(isinstance(request.exception(), BudgetSpent) for request in refused)
    assert len(model.requests) == 2


def test_an_invalid_answer_is_paid_for(migrated_database_url: str) -> None:
    model = budgeted(
        migrated_database_url, FakeLanguageModel([InvalidAnswer("Incomplete", USAGE)]), "0.03"
    )

    for _ in range(2):
        with pytest.raises(InvalidAnswer):
            model.ask(REQUEST)
    with pytest.raises(BudgetSpent):
        model.ask(REQUEST)


def test_a_failed_request_is_paid_for_only_if_it_may_have_been_billed(
    migrated_database_url: str,
) -> None:
    refused = LanguageModelUnavailable("Overloaded")
    model = budgeted(migrated_database_url, FakeLanguageModel([refused]), "0.02")
    for _ in range(3):
        with pytest.raises(LanguageModelUnavailable, match="Overloaded"):
            model.ask(REQUEST)

    timed_out = LanguageModelUnavailable("Timed out", possibly_billed=True)
    model = budgeted(migrated_database_url, FakeLanguageModel([timed_out]), "0.02")
    with pytest.raises(LanguageModelUnavailable, match="Timed out"):
        model.ask(REQUEST)
    with pytest.raises(BudgetSpent):
        model.ask(REQUEST)
