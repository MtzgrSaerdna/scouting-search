import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import StrEnum
from typing import Any

import httpx2
import pytest

from scouting_search.application.language_model import (
    InvalidAnswer,
    LanguageModelUnavailable,
    Request,
)
from scouting_search.infrastructure.claude import ClaudeLanguageModel


class Size(StrEnum):
    SMALL = "small"
    LARGE = "large"


@dataclass(frozen=True)
class Animal:
    name: str
    sizes: tuple[Size, ...]


REQUEST = Request("Describe the animal.", "An elephant", Animal, max_output_tokens=500)


def response(
    text: str = '{"name": "Elephant", "sizes": ["large"]}',
    stop_reason: str = "end_turn",
    **usage: int,
) -> dict[str, Any]:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "s"},
            {"type": "text", "text": text},
        ],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1000, "output_tokens": 200} | usage,
    }


def claude(
    handler: Callable[[httpx2.Request], httpx2.Response], model: str = "claude-opus-5-5"
) -> ClaudeLanguageModel:
    return ClaudeLanguageModel("test-key", model, transport=httpx2.MockTransport(handler))


def answering(body: dict[str, Any], status: int = 200) -> ClaudeLanguageModel:
    return claude(lambda _: httpx2.Response(status, json=body))


def test_the_answer_has_the_requested_structure() -> None:
    assert answering(response()).ask(REQUEST).value == Animal("Elephant", (Size.LARGE,))


def test_the_request_uses_only_the_given_key_and_asks_for_that_structure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "other-key")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "other-token")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://example.com")
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(200, json=response())

    claude(handler).ask(REQUEST)

    (request,) = sent
    body = json.loads(request.content)
    assert request.url == "https://api.anthropic.com/v1/messages"
    credentials = [request.headers.get(name) for name in ("authorization", "x-api-key")]
    assert [value for value in credentials if value] == ["Bearer test-key"]
    assert "other" not in str(request.headers.raw)
    assert body["model"] == "claude-opus-5-5"
    assert body["max_tokens"] == 500
    assert body["system"][0]["text"] == "Describe the animal."
    assert body["messages"] == [{"role": "user", "content": "An elephant"}]
    schema = body["output_config"]["format"]["schema"]
    assert schema["required"] == ["name", "sizes"]
    assert schema["additionalProperties"] is False


def test_the_cost_follows_from_the_tokens_including_the_cache() -> None:
    body = response(cache_creation_input_tokens=2000, cache_read_input_tokens=10000)

    usage = answering(body).ask(REQUEST).usage

    assert (usage.input_tokens, usage.output_tokens) == (13000, 200)
    # Per million tokens: 4 for input, 5 for writing to and 0.20 for reading from the cache, and 20
    # for output, so 0.004 + 0.010 + 0.002 + 0.004.
    assert usage.cost_usd == Decimal("0.020")


def test_the_highest_cost_is_known_before_asking() -> None:
    model = answering(response(output_tokens=500))

    highest = model.highest_cost(REQUEST)

    # 500 output tokens cost 0.01, and the request cannot take more than a few hundred tokens.
    assert Decimal("0.01") < highest < Decimal("0.02")


def test_the_highest_cost_allows_for_characters_that_take_several_tokens() -> None:
    model = answering(response())
    emojis = replace(REQUEST, content="\N{SOCCER BALL}" * 1000)

    # 1,000 characters of 3 bytes, at $5 per million tokens for writing to the cache
    assert model.highest_cost(emojis) - model.highest_cost(REQUEST) > Decimal("0.010")


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (response(text='{"name": "Eleph', stop_reason="max_tokens"), "max_tokens"),
        (response(text="", stop_reason="refusal"), "refusal"),
        (response(text='{"name": "Elephant", "sizes": ["huge"]}'), "sizes"),
    ],
)
def test_an_unusable_answer_is_reported_with_what_it_cost(
    body: dict[str, Any], reason: str
) -> None:
    with pytest.raises(InvalidAnswer, match=reason) as error:
        answering(body).ask(REQUEST)

    assert error.value.usage.cost_usd == Decimal("0.008")


@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500, 529])
def test_errors_of_the_service_mean_that_the_model_is_unavailable(status: int) -> None:
    body = {"type": "error", "error": {"type": "some_error", "message": "Credit is too low"}}

    with pytest.raises(LanguageModelUnavailable, match="Credit is too low") as error:
        answering(body, status).ask(REQUEST)

    assert not error.value.possibly_billed


@pytest.mark.parametrize(
    ("failure", "possibly_billed"),
    [
        (httpx2.ConnectError, False),
        (httpx2.ConnectTimeout, False),
        (httpx2.ReadTimeout, True),
        (httpx2.ReadError, True),
    ],
)
def test_a_failed_connection_means_that_the_model_is_unavailable(
    failure: type[httpx2.TransportError], possibly_billed: bool
) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise failure("failed", request=request)

    with pytest.raises(LanguageModelUnavailable) as error:
        claude(handler).ask(REQUEST)

    assert error.value.possibly_billed == possibly_billed


@pytest.mark.parametrize("status", [None, 429, 529])
def test_a_failed_request_is_never_repeated_unnoticed(status: int | None) -> None:
    """Each attempt could be billed, but only the last one would be reported."""
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        if status is None:
            raise httpx2.ReadTimeout("timed out", request=request)
        return httpx2.Response(status, json={"type": "error", "error": {"message": "Busy"}})

    with pytest.raises(LanguageModelUnavailable):
        claude(handler).ask(REQUEST)

    assert len(sent) == 1


def test_a_model_without_a_known_price_is_refused() -> None:
    with pytest.raises(ValueError, match="claude-unknown"):
        claude(lambda _: httpx2.Response(200), model="claude-unknown")
