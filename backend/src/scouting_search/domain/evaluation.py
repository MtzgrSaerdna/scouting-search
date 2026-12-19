"""What is expected of a search, and how an answer is compared with it."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from scouting_search.domain.competition import Competition
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.search_criteria import SearchCriteria, StatisticPreference
from scouting_search.domain.statistics import Level, Statistic

FILTERS = (
    "positions",
    "competitions",
    "feet",
    "min_age",
    "max_age",
    "min_height_cm",
    "max_height_cm",
    "min_minutes",
    "max_minutes",
)


class Language(StrEnum):
    ENGLISH = "english"
    GERMAN = "german"


@dataclass(frozen=True, order=True)
class ExpectedPlayer:
    id: int
    competition: Competition
    name: str
    """Only for readers. The other two identify the profile."""


@dataclass(frozen=True)
class UnsupportedWish:
    """A part of a query that no filter, style or statistic covers."""

    wish: str
    words: Mapping[Language, tuple[str, ...]]

    def is_reported_in(self, not_applied: Sequence[str], language: Language) -> bool:
        """Whether one of the words appears. A rough check: it does not understand the text."""
        reported = " ".join(not_applied).lower()
        return any(word.lower() in reported for word in self.words[language])


@dataclass(frozen=True)
class EvaluationQuery:
    """One scouting query in both languages, with the same expected results."""

    name: str
    texts: Mapping[Language, str]
    note: str
    criteria: SearchCriteria
    """A correct interpretation. Only its filters are the only correct ones."""
    rule: tuple[StatisticPreference, ...]
    """Which of the players who pass the filters are expected, see meets_rule()."""
    expected: tuple[ExpectedPlayer, ...]
    unsupported: tuple[UnsupportedWish, ...]

    @property
    def shared_statistics(self) -> tuple[Statistic, ...]:
        """Those in both the rule and the criteria. They make finding the expected players easier,
        because the ranking then looks at the same numbers."""
        wanted = {preference.statistic for preference in self.criteria.statistics}
        return tuple(p.statistic for p in self.rule if p.statistic in wanted)


@dataclass(frozen=True)
class EvaluationSet:
    reviewed: bool
    """Whether the maintainer has reviewed the expected results."""
    queries: tuple[EvaluationQuery, ...]


def rule_limits(rule: Sequence[StatisticPreference]) -> tuple[int, int]:
    """From which percentile a value is high, and below which it is low. The same for all queries,
    but less strict if a player has to meet several conditions at once."""
    return (70, 30) if len(rule) == 1 else (50, 50)


def meets_rule(profile: PlayerProfile, rule: Sequence[StatisticPreference]) -> bool:
    """Deliberately not how the ranking works: every condition must be met, and order is unknown."""
    high, low = rule_limits(rule)

    def is_met(preference: StatisticPreference) -> bool:
        value = profile.statistics.get(preference.statistic)
        if value is None:
            return False
        if preference.preferred is Level.HIGH:
            return value.percentile >= high
        return value.percentile < low

    return all(is_met(preference) for preference in rule)


def passes_filters(profile: PlayerProfile, criteria: SearchCriteria) -> bool:
    """Written independently of the database query of the search, so that the expected players do
    not inherit its mistakes."""

    def within(value: int | None, lowest: int | None, highest: int | None) -> bool:
        if lowest is None and highest is None:
            return True
        return (
            value is not None
            and (lowest is None or value >= lowest)
            and (highest is None or value <= highest)
        )

    player = profile.player
    return (
        (not criteria.positions or profile.position in criteria.positions)
        and (not criteria.competitions or profile.competition in criteria.competitions)
        and (not criteria.feet or player.foot in criteria.feet)
        and within(profile.age, criteria.min_age, criteria.max_age)
        and within(player.height_cm, criteria.min_height_cm, criteria.max_height_cm)
        and within(profile.minutes, criteria.min_minutes, criteria.max_minutes)
    )


@dataclass(frozen=True)
class FilterComparison:
    """The names of the filters that are set in at least one of two search criteria."""

    right: tuple[str, ...]
    wrong: tuple[str, ...]
    """Set in both, but to something else."""
    missed: tuple[str, ...]
    invented: tuple[str, ...]

    @property
    def all_right(self) -> bool:
        return not (self.wrong or self.missed or self.invented)


def compare_filters(expected: SearchCriteria, found: SearchCriteria) -> FilterComparison:
    groups: dict[str, list[str]] = {"right": [], "wrong": [], "missed": [], "invented": []}
    for name in FILTERS:
        wanted, got = _comparable(expected, name), _comparable(found, name)
        if wanted is None and got is None:
            continue
        if wanted == got:
            groups["right"].append(name)
        elif got is None:
            groups["missed"].append(name)
        elif wanted is None:
            groups["invented"].append(name)
        else:
            groups["wrong"].append(name)
    return FilterComparison(**{group: tuple(names) for group, names in groups.items()})


def _comparable(criteria: SearchCriteria, name: str) -> object:
    """None if the filter is not set."""
    value = getattr(criteria, name)
    return (frozenset(value) or None) if isinstance(value, tuple) else value
