from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import anthropic
import httpx2
from pydantic import TypeAdapter, ValidationError

from scouting_search.application.language_model import (
    Answer,
    InvalidAnswer,
    LanguageModelUnavailable,
    Request,
    Usage,
)


@dataclass(frozen=True)
class Price:
    """In US dollars per million tokens."""

    input: Decimal
    cache_write: Decimal
    cache_read: Decimal
    output: Decimal

    def cost(
        self, input_tokens: int, output_tokens: int, cache_write: int = 0, cache_read: int = 0
    ) -> Decimal:
        return (
            self.input * input_tokens
            + self.cache_write * cache_write
            + self.cache_read * cache_read
            + self.output * output_tokens
        ) / 1_000_000


# From https://platform.claude.com/docs/en/about-claude/pricing on 2026-12-19. Those of Haiku are
# for prompts of up to 100,000 tokens.
PRICES: Mapping[str, Price] = {
    "claude-opus-5-5": Price(Decimal(4), Decimal(5), Decimal("0.20"), Decimal(20)),
    "claude-sonnet-5-5": Price(Decimal(2), Decimal("2.50"), Decimal("0.10"), Decimal(10)),
    "claude-haiku-5-5": Price(Decimal("0.10"), Decimal("0.125"), Decimal("0.01"), Decimal("0.50")),
}


class ClaudeLanguageModel:
    """Uses only the API key it is given, never other credentials of the machine."""

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        timeout_seconds: float = 120,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        if model not in PRICES:
            raise ValueError(f"The price of {model} is unknown. Known: {', '.join(PRICES)}")
        self._model = model
        self._client = anthropic.Anthropic(
            api_key=api_key,
            base_url="https://api.anthropic.com",
            timeout=timeout_seconds,
            # Each attempt could be billed, but only the last one would be counted.
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=transport) if transport else None,
        )

    @property
    def name(self) -> str:
        return self._model

    def ask[T](self, request: Request[T]) -> Answer[T]:
        try:
            message = self._client.messages.create(
                model=self._model,
                max_tokens=request.max_output_tokens,
                system=[
                    {
                        "type": "text",
                        "text": request.instructions,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": request.content}],
                output_config={
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": _schema(request.answer)},
                },
            )
        except anthropic.APIStatusError as error:
            raise LanguageModelUnavailable(
                f"Claude answered with an error ({error.status_code}): {error.message}"
            ) from error
        except anthropic.APIError as error:
            raise LanguageModelUnavailable(
                f"Claude cannot be reached: {error}",
                # Once connected, Claude may finish the answer even if nobody waits for it.
                possibly_billed=not isinstance(
                    error.__cause__, httpx2.ConnectError | httpx2.ConnectTimeout
                ),
            ) from error

        usage = self._usage(message.usage)
        if message.stop_reason != "end_turn":
            raise InvalidAnswer(f"The answer ended early: {message.stop_reason}", usage)
        text = "".join(block.text for block in message.content if block.type == "text")
        try:
            return Answer(TypeAdapter(request.answer).validate_json(text), usage)
        except ValidationError as error:
            raise InvalidAnswer(f"The answer has the wrong structure: {error}", usage) from error

    def highest_cost(self, request: Request[object]) -> Decimal:
        return highest_cost(request, PRICES[self._model])

    def _usage(self, usage: anthropic.types.Usage) -> Usage:
        written = usage.cache_creation_input_tokens or 0
        read = usage.cache_read_input_tokens or 0
        return Usage(
            input_tokens=usage.input_tokens + written + read,
            output_tokens=usage.output_tokens,
            cost_usd=PRICES[self._model].cost(
                usage.input_tokens, usage.output_tokens, written, read
            ),
        )


def highest_cost(request: Request[object], price: Price) -> Decimal:
    # No text takes a token for less than about 2 characters, except for those outside ASCII,
    # which can take one per byte. Writing to the cache costs most.
    text = _input_text(request)
    tokens = len(text) // 2 + len(text.encode()) - len(text) + 300
    return price.cost(0, request.max_output_tokens, cache_write=tokens)


def estimate_input_tokens(request: Request[object]) -> int:
    """A rough estimate. Only Claude itself can count its tokens, and that needs an API key."""
    return round(len(_input_text(request)) / 2.7) + 100


def _schema(answer: type[Any]) -> dict[str, Any]:
    return anthropic.transform_schema(TypeAdapter(answer).json_schema())


def _input_text(request: Request[object]) -> str:
    return f"{request.instructions}{request.content}{_schema(request.answer)}"
