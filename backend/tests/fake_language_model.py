"""Stands in for the language model in tests. What it returns must never be shown as a report."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import cast

from scouting_search.application.language_model import Answer, Request, Usage

USAGE = Usage(input_tokens=1000, output_tokens=500, cost_usd=Decimal("0.01"))


@dataclass
class FakeLanguageModel:
    """Gives the answers in order, and the last one again and again. Exceptions are raised."""

    answers: Sequence[object]
    name: str = "fake"
    requests: list[Request[object]] = field(default_factory=list)

    def ask[T](self, request: Request[T]) -> Answer[T]:
        self.requests.append(cast(Request[object], request))
        answer = self.answers[min(len(self.requests), len(self.answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return Answer(cast(T, answer), USAGE)

    def highest_cost(self, request: Request[object]) -> Decimal:
        return Decimal("0.02")
