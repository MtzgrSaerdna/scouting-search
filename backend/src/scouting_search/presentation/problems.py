"""What the API tells the scout, as codes. The frontend puts them into words, in the language of the
interface."""

from enum import StrEnum
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel

type Source = Literal["synthetic_report"]
"""Where a passage comes from. Must be shown with it, see ADR 0002."""


class Unavailability(StrEnum):
    """Why searching is not possible at all."""

    NO_API_KEY = "no_api_key"
    NO_REPORTS = "no_reports"


class LanguageModelProblem(StrEnum):
    BUDGET_SPENT = "budget_spent"
    UNUSABLE_ANSWER = "unusable_answer"
    UNAVAILABLE = "language_model_unavailable"


class TraitsProblem(StrEnum):
    DATABASE_UNAVAILABLE = "database_unavailable"
    NONE_KNOWN = "no_traits_known"


class PlainProblem(BaseModel):
    code: Unavailability | LanguageModelProblem | TraitsProblem


class RateLimited(BaseModel):
    code: Literal["rate_limited"] = "rate_limited"
    minutes: int
    """How long to wait."""


class NothingDescribed(BaseModel):
    code: Literal["nothing_to_search_for"] = "nothing_to_search_for"
    not_applied: list[str]
    """What the query asks for instead, in its language."""


type Problem = PlainProblem | RateLimited | NothingDescribed
"""Why a request failed. The detail of an HTTP error, except for an invalid request."""


def http_error(
    status_code: int, problem: Problem, headers: dict[str, str] | None = None
) -> HTTPException:
    return HTTPException(status_code, problem.model_dump(mode="json"), headers)
