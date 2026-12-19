from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

from scouting_search.domain.competition import Competition
from scouting_search.domain.player import Foot, Position
from scouting_search.domain.statistics import Level, Statistic


@dataclass(frozen=True)
class StatisticPreference:
    statistic: Statistic
    preferred: Level


class Filter(StrEnum):
    POSITION = "position"
    COMPETITION = "competition"
    AGE = "age"
    HEIGHT = "height"
    FOOT = "foot"
    MINUTES = "minutes"


@dataclass(frozen=True)
class SearchCriteria:
    """What was understood from a scouting query.

    An empty or missing filter does not restrict anything. Limits are inclusive.
    """

    positions: tuple[Position, ...]
    competitions: tuple[Competition, ...]
    feet: tuple[Foot, ...]
    min_age: int | None
    max_age: int | None
    min_height_cm: int | None
    max_height_cm: int | None
    min_minutes: int | None
    max_minutes: int | None

    style: str
    """The playing style in English, whatever the language of the query. Influences the ranking."""
    statistics: tuple[StatisticPreference, ...]
    """The statistics that show the playing style. They influence the ranking, too."""

    not_applied: tuple[str, ...]
    """The parts of the query that nothing above covers, so that the scout learns about them."""

    def filter_by_filter(self) -> list[tuple[Filter, "SearchCriteria"]]:
        """The filters that are set, each with the criteria that contain it and those before it."""
        values: dict[Filter, dict[str, Any]] = {
            Filter.POSITION: {"positions": self.positions},
            Filter.COMPETITION: {"competitions": self.competitions},
            Filter.AGE: {"min_age": self.min_age, "max_age": self.max_age},
            Filter.HEIGHT: {
                "min_height_cm": self.min_height_cm,
                "max_height_cm": self.max_height_cm,
            },
            Filter.FOOT: {"feet": self.feet},
            Filter.MINUTES: {"min_minutes": self.min_minutes, "max_minutes": self.max_minutes},
        }
        criteria, steps = NO_CRITERIA, []
        for name, fields in values.items():
            if any(value is not None and value != () for value in fields.values()):
                criteria = replace(criteria, **fields)
                steps.append((name, criteria))
        return steps

    @property
    def is_empty(self) -> bool:
        """Whether there is nothing to search for."""
        filters = (self.positions, self.competitions, self.feet)
        limits = (
            self.min_age,
            self.max_age,
            self.min_height_cm,
            self.max_height_cm,
            self.min_minutes,
            self.max_minutes,
        )
        return (
            not any(filters)
            and all(limit is None for limit in limits)
            and not self.style.strip()
            and not self.statistics
        )


NO_CRITERIA = SearchCriteria(
    positions=(),
    competitions=(),
    feet=(),
    min_age=None,
    max_age=None,
    min_height_cm=None,
    max_height_cm=None,
    min_minutes=None,
    max_minutes=None,
    style="",
    statistics=(),
    not_applied=(),
)
"""Every player matches."""
