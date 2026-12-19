"""Commands that pay for many answers, with a limit for each run."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal

from scouting_search.application.language_model import (
    Answer,
    BudgetSpent,
    InvalidAnswer,
    LanguageModel,
    LanguageModelUnavailable,
    Request,
)

ATTEMPTS = 3


class CappedLanguageModel:
    """Asks another language model, as long as that cannot exceed a total in US dollars.

    Counts from zero, for one run of a command. A request that may have been billed although no
    answer arrived counts with its highest cost.
    """

    def __init__(self, model: LanguageModel, max_cost_usd: Decimal) -> None:
        self._model = model
        self.max_cost_usd = max_cost_usd
        self.spent_usd = Decimal(0)
        self.unanswered_usd = Decimal(0)
        """The part of it that may not have been billed."""

    @property
    def name(self) -> str:
        return self._model.name

    @property
    def spending(self) -> str:
        """For people."""
        spent = f"Spent ${self.spent_usd:.2f}"
        if self.unanswered_usd:
            spent += f", including up to ${self.unanswered_usd:.2f} for a request without an answer"
        return spent

    def highest_cost(self, request: Request[object]) -> Decimal:
        return self._model.highest_cost(request)

    def ask[T](self, request: Request[T]) -> Answer[T]:
        """Also raises BudgetSpent."""
        highest = self._model.highest_cost(request)
        if self.spent_usd + highest > self.max_cost_usd:
            raise BudgetSpent(
                f"Spent ${self.spent_usd:.2f} of at most ${self.max_cost_usd}, and the next "
                f"request could cost ${highest:.2f}"
            )
        try:
            answer = self._model.ask(request)
        except InvalidAnswer as error:
            self.spent_usd += error.usage.cost_usd
            raise
        except LanguageModelUnavailable as error:
            if error.possibly_billed:
                self.spent_usd += highest
                self.unanswered_usd += highest
            raise
        self.spent_usd += answer.usage.cost_usd
        return answer


@dataclass(frozen=True)
class Outcome[T]:
    value: T | None
    """None if every answer was rejected."""
    problems: Sequence[str]
    """Why the last answer was rejected. Empty if it was accepted."""
    cost_usd: Decimal
    """Includes rejected answers."""


def ask_until_accepted[T](
    model: LanguageModel, request: Request[T], find_problems: Callable[[T], list[str]]
) -> Outcome[T]:
    """Asks again, naming the problems, if an answer has some.

    Passes on LanguageModelUnavailable.
    """
    cost = Decimal(0)
    problems: list[str] = []
    for _ in range(ATTEMPTS):
        try:
            answer = model.ask(_with_feedback(request, problems) if problems else request)
        except InvalidAnswer as error:
            cost += error.usage.cost_usd
            problems = [str(error)]
            continue
        cost += answer.usage.cost_usd
        problems = find_problems(answer.value)
        if not problems:
            return Outcome(answer.value, [], cost)
    return Outcome(None, problems, cost)


def _with_feedback[T](request: Request[T], problems: Sequence[str]) -> Request[T]:
    rejected = "\n".join(f"- {problem}" for problem in problems)
    return replace(
        request,
        content=f"{request.content}\n\nAvoid these problems of a previous draft:\n{rejected}",
    )
