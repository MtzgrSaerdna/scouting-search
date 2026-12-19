import logging
import time
from collections.abc import Iterator
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StringConstraints

from scouting_search.application.embedder import Embedder
from scouting_search.application.language_model import (
    BudgetSpent,
    InvalidAnswer,
    LanguageModel,
    LanguageModelUnavailable,
    Usage,
)
from scouting_search.application.search_players import (
    MAX_QUERY_LENGTH,
    Filtered,
    Interpreted,
    Justified,
    NothingToSearchFor,
    Ranked,
    SearchResult,
    ShortlistedPlayer,
    Step,
    search_players,
    search_step_by_step,
)
from scouting_search.domain.player import Foot, Position
from scouting_search.domain.search_criteria import Filter, SearchCriteria
from scouting_search.domain.shortlist import (
    MEAN_WEIGHT,
    WEAKEST_WISH_WEIGHT,
    Evidence,
    StatisticEvidence,
)
from scouting_search.domain.statistics import Statistic
from scouting_search.domain.synthetic_report import SYNTHETIC_LABEL
from scouting_search.infrastructure import embedding_model
from scouting_search.infrastructure.budget import BudgetedLanguageModel
from scouting_search.infrastructure.claude import ClaudeLanguageModel
from scouting_search.infrastructure.onnx_embedder import OnnxEmbedder
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.presentation.rate_limit import RateLimiter
from scouting_search.presentation.settings import Settings

logger = logging.getLogger(__name__)

CLAUDE_TIMEOUT_SECONDS = 60
"""Per request, of which a search needs two."""


class ScoutingQuery(BaseModel):
    query: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUERY_LENGTH)
    ]


class Availability(BaseModel):
    available: bool
    message: str | None
    """Why searching is not possible."""
    max_query_length: int = MAX_QUERY_LENGTH


class StatisticOut(BaseModel):
    type: Literal["statistic"] = "statistic"
    statistic: Statistic
    value: float
    is_rate: bool
    percentile: int


class PassageOut(BaseModel):
    type: Literal["passage"] = "passage"
    text: str
    label: str = SYNTHETIC_LABEL


class ClaimOut(BaseModel):
    text: str
    evidence: list[StatisticOut | PassageOut]


class PlayerOut(BaseModel):
    id: int
    name: str
    clubs: list[str]
    competition: str
    position: Position
    age: int
    foot: Foot | None
    height_cm: int | None
    minutes: int
    rationale: list[ClaimOut] | None
    problem: str | None
    """Why this player has no rationale."""


class ResultOut(BaseModel):
    criteria: SearchCriteria
    shortlist: list[PlayerOut]
    message: str | None
    """Why nobody on the shortlist has a rationale."""
    warning: str | None
    """Why the order is less reliable than usual."""


class UsageOut(BaseModel):
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class StepOut(BaseModel):
    seconds: float
    """How long the step took."""


class InterpretedOut(StepOut):
    type: Literal["interpreted"] = "interpreted"
    criteria: SearchCriteria
    usage: UsageOut


class RemainingOut(BaseModel):
    filter: Filter
    remaining: int


class FilteredOut(StepOut):
    type: Literal["filtered"] = "filtered"
    searchable: int
    filters: list[RemainingOut]


class WishScoreOut(BaseModel):
    total: float
    statistics: list[float]


class ScoreOut(BaseModel):
    name: str
    competition: str
    total: float
    style: float | None
    wishes: list[WishScoreOut]


class RankedOut(StepOut):
    type: Literal["ranked"] = "ranked"
    embedder: str | None
    weakest_wish_weight: float = WEAKEST_WISH_WEIGHT
    mean_weight: float = MEAN_WEIGHT
    players: list[ScoreOut]


class JustifiedOut(StepOut):
    type: Literal["justified"] = "justified"
    usage: UsageOut
    accepted: int


class FinishedOut(BaseModel):
    type: Literal["finished"] = "finished"
    result: ResultOut


class FailedOut(BaseModel):
    type: Literal["failed"] = "failed"
    message: str


def search_router(
    settings: Settings, language_model: LanguageModel | None, embedder: Embedder | None
) -> APIRouter:
    """Offers searching if there is a language model, or a key for one."""
    router = APIRouter()
    repository = PostgresPlayerRepository(settings.database_url)
    limiter = RateLimiter()

    if language_model is None and settings.claude_api_key:
        language_model = ClaudeLanguageModel(
            settings.claude_api_key.get_secret_value(),
            settings.claude_model,
            timeout_seconds=CLAUDE_TIMEOUT_SECONDS,
        )
    if language_model is not None and embedder is None:
        # Already there in the container. Not loaded at all if it is of no use, to save memory.
        embedding_model.download(settings.embedding_model_directory)
        embedder = OnnxEmbedder(settings.embedding_model_directory)
    budgeted = language_model and BudgetedLanguageModel(
        language_model, settings.database_url, settings.daily_budget_eur
    )

    def why_unavailable() -> str | None:
        if embedder is None:
            return "Search is unavailable, because no API key for the language model is configured."
        if not repository.has_searchable_reports(embedder.name):
            return "Search is unavailable, because no synthetic reports have been loaded yet."
        return None

    def limit_rate(request: Request) -> None:
        # Behind the proxy, this is the address that the proxy saw. See compose.yaml.
        address = request.client.host if request.client else "unknown"
        if seconds := limiter.seconds_to_wait(address):
            minutes = (seconds + 59) // 60
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Too many searches from your address. Try again in "
                f"{minutes} {'minute' if minutes == 1 else 'minutes'}.",
                headers={"Retry-After": str(seconds)},
            )

    @router.get("/search")
    def availability() -> Availability:
        message = why_unavailable()
        return Availability(available=message is None, message=message)

    def require_available() -> None:
        if reason := why_unavailable():
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, reason)

    @router.post("/search", dependencies=[Depends(limit_rate), Depends(require_available)])
    def search(body: ScoutingQuery) -> ResultOut:
        """Errors have a detail that can be shown to the scout."""
        assert budgeted and embedder
        try:
            result = search_players(body.query, budgeted, embedder, repository)
        except NothingToSearchFor as error:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, _explain_failure(error)
            ) from error
        except (LanguageModelUnavailable, InvalidAnswer) as error:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, _explain_failure(error)
            ) from error
        return _result(result)

    @router.post("/search/steps", dependencies=[Depends(limit_rate), Depends(require_available)])
    def search_with_steps(body: ScoutingQuery) -> StreamingResponse:
        """The same search, but each step is sent as a line of JSON as soon as it is finished. The
        last line has the type "finished" or "failed"."""
        assert budgeted and embedder
        steps = search_step_by_step(body.query, budgeted, embedder, repository)
        return StreamingResponse(_lines(steps), media_type="application/x-ndjson")

    return router


def _lines(steps: Iterator[Step | SearchResult]) -> Iterator[str]:
    started = time.monotonic()
    try:
        for step in steps:
            now = time.monotonic()
            yield _step(step, round(now - started, 2)).model_dump_json() + "\n"
            started = now
    except (NothingToSearchFor, LanguageModelUnavailable, InvalidAnswer) as error:
        yield FailedOut(message=_explain_failure(error)).model_dump_json() + "\n"


def _step(step: Step | SearchResult, seconds: float) -> BaseModel:
    match step:
        case Interpreted():
            usage = _usage(step.model, step.usage)
            return InterpretedOut(seconds=seconds, criteria=step.criteria, usage=usage)
        case Filtered():
            filters = [RemainingOut(filter=name, remaining=left) for name, left in step.remaining]
            return FilteredOut(seconds=seconds, searchable=step.searchable, filters=filters)
        case Ranked():
            players = [
                ScoreOut(
                    name=ranked.player.profile.player.name,
                    competition=ranked.player.profile.competition,
                    total=ranked.score.total,
                    style=ranked.score.style,
                    wishes=[
                        WishScoreOut(total=wish.total, statistics=list(wish.statistics))
                        for wish in ranked.score.wishes
                    ],
                )
                for ranked in step.shortlist
            ]
            return RankedOut(seconds=seconds, embedder=step.embedder, players=players)
        case Justified():
            usage = _usage(step.model, step.usage)
            return JustifiedOut(seconds=seconds, usage=usage, accepted=step.accepted)
        case SearchResult():
            return FinishedOut(result=_result(step))


def _usage(model: str, usage: Usage) -> UsageOut:
    return UsageOut(
        model=model,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cost_usd=float(usage.cost_usd),
    )


def _result(result: SearchResult) -> ResultOut:
    message = None
    if result.justification_error:
        message = f"The rationales are missing. {_explain(result.justification_error)}"
    warning = None
    if result.shortlist and result.criteria.style_ranks_alone:
        warning = (
            "This order is less reliable. No statistic shows directly what the query asks for, so "
            "the players are only ranked by how similar their synthetic reports are to the "
            "playing style."
        )
    return ResultOut(
        criteria=result.criteria,
        shortlist=[_player(player) for player in result.shortlist],
        message=message,
        warning=warning,
    )


def _explain_failure(error: NothingToSearchFor | LanguageModelUnavailable | InvalidAnswer) -> str:
    if isinstance(error, NothingToSearchFor):
        return _nothing_to_search_for(error.criteria)
    return f"Search failed. {_explain(error)}"


def _nothing_to_search_for(criteria: SearchCriteria) -> str:
    message = (
        "The query contains nothing to search for. Describe a player by position, age, "
        "competition, minutes, preferred foot, height or playing style."
    )
    if criteria.not_applied:
        message += f" Not available: {'; '.join(criteria.not_applied)}."
    return message


def _explain(error: LanguageModelUnavailable | InvalidAnswer) -> str:
    """For the scout. The details are only logged."""
    logger.warning("The language model did not help: %s", error)
    match error:
        case BudgetSpent():
            return (
                "The daily budget for the language model is spent. It is renewed at midnight UTC."
            )
        case InvalidAnswer():
            return "The language model gave an unusable answer. Trying again may help."
        case _:
            return "The language model is unavailable at the moment. Try again later."


def _player(shortlisted: ShortlistedPlayer) -> PlayerOut:
    profile = shortlisted.player.profile
    player = profile.player
    rationale = shortlisted.rationale
    return PlayerOut(
        id=player.id,
        name=player.name,
        clubs=list(profile.clubs),
        competition=profile.competition,
        position=profile.position,
        age=profile.age,
        foot=player.foot,
        height_cm=player.height_cm,
        minutes=profile.minutes,
        rationale=rationale
        and [
            ClaimOut(text=claim.text, evidence=[_evidence(item) for item in claim.evidence])
            for claim in rationale.claims
        ],
        problem=shortlisted.problem,
    )


def _evidence(evidence: Evidence) -> StatisticOut | PassageOut:
    if not isinstance(evidence, StatisticEvidence):
        return PassageOut(text=evidence.text)
    return StatisticOut(
        statistic=evidence.statistic,
        value=evidence.value.value,
        is_rate=evidence.statistic.is_rate,
        percentile=evidence.value.percentile,
    )
