"""Reads the evaluation set. The file itself explains what it contains."""

import tomllib
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from scouting_search.domain.competition import Competition
from scouting_search.domain.evaluation import (
    EvaluationQuery,
    EvaluationSet,
    ExpectedPlayer,
    Language,
    UnsupportedWish,
)
from scouting_search.domain.player import Foot, Position
from scouting_search.domain.search_criteria import (
    MAX_STATISTICS_PER_WISH,
    SearchCriteria,
    StatisticPreference,
    Wish,
)
from scouting_search.domain.statistics import Level, Statistic


class _Table(BaseModel):
    model_config = ConfigDict(extra="forbid")  # so that a misspelled key is noticed


class _Wish(_Table):
    wish: str
    statistics: dict[Statistic, Level] = Field(min_length=1, max_length=MAX_STATISTICS_PER_WISH)


class _Criteria(_Table):
    positions: tuple[Position, ...] = ()
    competitions: tuple[Competition, ...] = ()
    feet: tuple[Foot, ...] = ()
    min_age: int | None = None
    max_age: int | None = None
    min_height_cm: int | None = None
    max_height_cm: int | None = None
    min_minutes: int | None = None
    max_minutes: int | None = None
    style: str
    wishes: tuple[_Wish, ...]


class _Player(_Table):
    id: int
    competition: Competition
    name: str


class _Expected(_Table):
    rule: dict[Statistic, Level] = Field(min_length=1)
    players: tuple[_Player, ...]


class _Unsupported(_Table):
    wish: str
    english: tuple[str, ...]
    german: tuple[str, ...]


class _Query(_Table):
    name: str
    english: str
    german: str
    note: str = ""
    criteria: _Criteria
    expected: _Expected
    unsupported: tuple[_Unsupported, ...] = ()


class _File(_Table):
    reviewed: bool
    query: tuple[_Query, ...]


def load_evaluation_set(file: Path) -> EvaluationSet:
    """Raises ValueError if the file does not have the expected structure."""
    content = _File.model_validate(tomllib.loads(file.read_text(encoding="utf-8")))
    return EvaluationSet(content.reviewed, tuple(_to_query(query) for query in content.query))


def _to_query(query: _Query) -> EvaluationQuery:
    filters = query.criteria.model_dump(exclude={"wishes"})
    return EvaluationQuery(
        name=query.name,
        texts={Language.ENGLISH: query.english, Language.GERMAN: query.german},
        note=query.note,
        criteria=SearchCriteria(
            **filters,
            wishes=tuple(
                Wish(wish.wish, _preferences(wish.statistics)) for wish in query.criteria.wishes
            ),
            not_applied=tuple(unsupported.wish for unsupported in query.unsupported),
        ),
        rule=_preferences(query.expected.rule),
        expected=tuple(
            ExpectedPlayer(player.id, player.competition, player.name)
            for player in query.expected.players
        ),
        unsupported=tuple(
            UnsupportedWish(
                unsupported.wish,
                {Language.ENGLISH: unsupported.english, Language.GERMAN: unsupported.german},
            )
            for unsupported in query.unsupported
        ),
    )


def _preferences(levels: Mapping[Statistic, Level]) -> tuple[StatisticPreference, ...]:
    return tuple(StatisticPreference(statistic, level) for statistic, level in levels.items())
