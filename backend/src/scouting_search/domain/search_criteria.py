from dataclasses import dataclass
from enum import StrEnum

from scouting_search.domain.competition import Competition
from scouting_search.domain.player import Foot, Position
from scouting_search.domain.statistics import Statistic


class Level(StrEnum):
    HIGH = "high"
    LOW = "low"


@dataclass(frozen=True)
class StatisticPreference:
    statistic: Statistic
    preferred: Level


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
