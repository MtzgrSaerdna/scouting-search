from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class Request[T]:
    instructions: str
    content: str
    """What the instructions apply to. May come from a scout, so it is never treated as instructions
    by the adapter."""
    answer: type[T]
    """A dataclass that describes the structure of the answer."""
    max_output_tokens: int
    """Includes what the model writes while reasoning. A longer answer is an InvalidAnswer."""


@dataclass(frozen=True)
class Usage:
    """What a request was billed for."""

    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


@dataclass(frozen=True)
class Answer[T]:
    value: T
    usage: Usage


class LanguageModelUnavailable(Exception):
    """The model cannot be used at the moment. The message says why."""

    def __init__(self, reason: str, *, possibly_billed: bool = False) -> None:
        super().__init__(reason)
        self.possibly_billed = possibly_billed
        """Whether the model may have worked on the request, although no answer arrived."""


class BudgetSpent(LanguageModelUnavailable):
    """The request was not sent, because it could cost more than is left of a budget."""


class InvalidAnswer(Exception):
    """The model answered, but not with a complete answer of the requested structure."""

    def __init__(self, reason: str, usage: Usage) -> None:
        super().__init__(reason)
        self.usage = usage
        """Is billed all the same."""


class LanguageModel(Protocol):
    @property
    def name(self) -> str: ...

    def ask[T](self, request: Request[T]) -> Answer[T]:
        """Raises LanguageModelUnavailable or InvalidAnswer."""
        ...

    def highest_cost(self, request: Request[object]) -> Decimal:
        """The most that asking can cost in US dollars, known without asking. Compare it with what
        is left of a budget beforehand."""
        ...
