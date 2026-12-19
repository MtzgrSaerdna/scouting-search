import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, StringConstraints

from scouting_search.application.embedder import Embedder
from scouting_search.application.language_model import (
    BudgetSpent,
    InvalidAnswer,
    LanguageModel,
    LanguageModelUnavailable,
)
from scouting_search.application.search_players import (
    MAX_QUERY_LENGTH,
    NothingToSearchFor,
    ShortlistedPlayer,
    search_players,
)
from scouting_search.domain.player import Foot, Position
from scouting_search.domain.search_criteria import SearchCriteria
from scouting_search.domain.shortlist import Evidence, StatisticEvidence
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
"""Per request, of which a search needs two. Without retries, because the scout is waiting and each
one could be billed without being noticed."""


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
            max_retries=0,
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

    @router.post("/search", dependencies=[Depends(limit_rate)])
    def search(body: ScoutingQuery) -> ResultOut:
        """Errors have a detail that can be shown to the scout."""
        if reason := why_unavailable():
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, reason)
        assert budgeted and embedder
        try:
            result = search_players(body.query, budgeted, embedder, repository)
        except NothingToSearchFor as error:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, _nothing_to_search_for(error.criteria)
            ) from error
        except (LanguageModelUnavailable, InvalidAnswer) as error:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, f"Search failed. {_explain(error)}"
            ) from error
        message = None
        if result.justification_error:
            message = f"The rationales are missing. {_explain(result.justification_error)}"
        return ResultOut(
            criteria=result.criteria,
            shortlist=[_player(player) for player in result.shortlist],
            message=message,
        )

    return router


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
    profile = shortlisted.candidate.profile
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
