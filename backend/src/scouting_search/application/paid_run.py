from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal

from scouting_search.application.language_model import InvalidAnswer, LanguageModel, Request

ATTEMPTS = 3


class SpendingCapReached(Exception):
    """The next request could cost more than is left."""


@dataclass(frozen=True)
class Outcome[T]:
    value: T | None
    """None if every answer was rejected."""
    problems: Sequence[str]
    """Why the last answer was rejected. Empty if it was accepted."""
    cost_usd: Decimal
    """Includes rejected answers."""


class PaidRun:
    """Asks the model one request after the other and never spends more than the maximum."""

    def __init__(self, model: LanguageModel, max_cost_usd: Decimal) -> None:
        self.model = model
        self.max_cost_usd = max_cost_usd
        self.spent_usd = Decimal(0)

    def ask[T](self, request: Request[T], find_problems: Callable[[T], list[str]]) -> Outcome[T]:
        """Asks again, naming the problems, if an answer has some.

        Raises SpendingCapReached before the total cost could exceed the maximum, and passes on
        LanguageModelUnavailable.
        """
        before = self.spent_usd
        problems: list[str] = []
        for _ in range(ATTEMPTS):
            attempt = _with_feedback(request, problems) if problems else request
            if self.spent_usd + self.model.highest_cost(attempt) > self.max_cost_usd:
                raise SpendingCapReached(
                    f"Spent ${self.spent_usd:.2f} of at most ${self.max_cost_usd}"
                )
            try:
                answer = self.model.ask(attempt)
            except InvalidAnswer as error:
                self.spent_usd += error.usage.cost_usd
                problems = [str(error)]
                continue
            self.spent_usd += answer.usage.cost_usd
            problems = find_problems(answer.value)
            if not problems:
                return Outcome(answer.value, [], self.spent_usd - before)
        return Outcome(None, problems, self.spent_usd - before)


def _with_feedback[T](request: Request[T], problems: Sequence[str]) -> Request[T]:
    rejected = "\n".join(f"- {problem}" for problem in problems)
    return replace(
        request,
        content=f"{request.content}\n\nAvoid these problems of a previous draft:\n{rejected}",
    )
