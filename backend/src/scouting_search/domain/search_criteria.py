from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

from scouting_search.domain.competition import Competition
from scouting_search.domain.player import Foot, Position
from scouting_search.domain.statistics import Level, Statistic, statistics_for


@dataclass(frozen=True)
class StatisticPreference:
    statistic: Statistic
    preferred: Level


MAX_STATISTICS_PER_WISH = 2


@dataclass(frozen=True)
class Wish:
    """One thing that is asked for beyond the filters."""

    wish: str
    """In the language of the query."""
    statistics: tuple[StatisticPreference, ...]
    """Those that show it directly, at most MAX_STATISTICS_PER_WISH, the most direct one first.
    Empty if none does."""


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
    """The playing style in English, whatever the language of the query. Only breaks ties in the
    ranking, unless it ranks alone."""
    wishes: tuple[Wish, ...]
    """What the playing style consists of. Their statistics decide the ranking."""

    not_applied: tuple[str, ...]
    """The parts of the query that nothing above covers, so that the scout learns about them."""

    @property
    def covered_wishes(self) -> tuple[Wish, ...]:
        """Those that at least one statistic shows."""
        return tuple(wish for wish in self.wishes if wish.statistics)

    @property
    def statistics(self) -> tuple[StatisticPreference, ...]:
        """Those of all wishes, each only once."""
        return tuple(dict.fromkeys(s for wish in self.wishes for s in wish.statistics))

    @property
    def style_ranks_alone(self) -> bool:
        """Whether a style is wanted, but no statistic covers any wish."""
        return bool(self.style.strip()) and not self.statistics

    def with_usable_wishes(self) -> "SearchCriteria":
        """Leaves each wish only the statistics that can count: those that a wanted position has,
        and not too many. A wish that then influences nothing is listed as not applied instead."""
        available = {s for position in self.positions or Position for s in statistics_for(position)}

        def usable(wish: Wish) -> Wish:
            distinct = dict.fromkeys(s for s in wish.statistics if s.statistic in available)
            return replace(wish, statistics=tuple(distinct)[:MAX_STATISTICS_PER_WISH])

        criteria = replace(self, wishes=tuple(usable(wish) for wish in self.wishes))
        if criteria.style_ranks_alone:
            return criteria
        listed = {text.casefold() for text in self.not_applied}
        uncovered = tuple(
            wish.wish
            for wish in criteria.wishes
            if not wish.statistics and wish.wish.casefold() not in listed
        )
        return replace(
            criteria,
            wishes=criteria.covered_wishes,
            not_applied=(*self.not_applied, *uncovered),
        )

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
    wishes=(),
    not_applied=(),
)
"""Every player matches."""
