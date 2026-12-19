from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from scouting_search.domain.competition import Competition, Season
from scouting_search.domain.player import Player, Position, Role
from scouting_search.domain.statistics import Action, Statistic, StatisticValue, compare, measure

MIN_MINUTES = 900

# How defenders are told apart. The thresholds were chosen by comparing the result with well-known
# defenders, see docs/specs/mvp.md.
WIDE_ZONE = 20
MIN_MINUTES_FOR_POSITION = 30
MIN_TOUCHES_FOR_POSITION = 15


@dataclass(frozen=True)
class Appearance:
    """What a player did in one match."""

    player: Player
    role: Role
    club: str
    competition: Competition
    season: Season
    minutes: int
    actions: Mapping[Action, int]
    touches: int
    lateral_position: float | None
    """Median position across the pitch when touching the ball: 0 is the left touchline from the
    player's own point of view, 100 the right one."""


@dataclass(frozen=True)
class PlayerProfile:
    """Identified by player, competition and season."""

    player: Player
    competition: Competition
    season: Season
    clubs: tuple[str, ...]
    """In the order in which the player appeared for them."""
    position: Position
    position_share: float | None
    """For defenders, whose position is derived: the share of minutes played in it."""
    age: int
    """On the reference date of the season."""
    minutes: int
    matches: int
    totals: Mapping[Action, int]
    """Without actions that never occurred."""
    statistics: Mapping[Statistic, StatisticValue]

    @property
    def key(self) -> tuple[int, Competition, str]:
        """The player, the competition and the name of the season."""
        return self.player.id, self.competition, self.season.name


def build_profiles(appearances: Iterable[Appearance]) -> list[PlayerProfile]:
    """Aggregates appearances, given in chronological order, for everyone with enough minutes.

    Percentiles compare all resulting profiles in the same position, across competitions.
    """
    grouped: dict[tuple[int, Competition, Season], list[Appearance]] = defaultdict(list)
    for appearance in appearances:
        key = (appearance.player.id, appearance.competition, appearance.season)
        grouped[key].append(appearance)
    drafts = [
        _Draft(group)
        for group in grouped.values()
        if sum(appearance.minutes for appearance in group) >= MIN_MINUTES
    ]

    peers: dict[tuple[Position, Statistic], list[float]] = defaultdict(list)
    for draft in drafts:
        for statistic, value in draft.values.items():
            peers[draft.position, statistic].append(value)
    return [draft.finish(peers) for draft in drafts]


class _Draft:
    """A profile that has not been compared with its peers yet."""

    def __init__(self, appearances: Sequence[Appearance]) -> None:
        self.appearances = appearances
        self.minutes = sum(appearance.minutes for appearance in appearances)
        self.totals: Counter[Action] = Counter()
        for appearance in appearances:
            self.totals.update(appearance.actions)
        self.position, self.position_share = _position(appearances)
        self.values = measure(self.position, self.totals, self.minutes)

    def finish(self, peers: Mapping[tuple[Position, Statistic], Sequence[float]]) -> PlayerProfile:
        first = self.appearances[0]
        return PlayerProfile(
            player=first.player,
            competition=first.competition,
            season=first.season,
            clubs=tuple(dict.fromkeys(appearance.club for appearance in self.appearances)),
            position=self.position,
            position_share=self.position_share,
            age=first.player.age_on(first.season.reference_date),
            minutes=self.minutes,
            matches=len(self.appearances),
            totals=dict(self.totals),
            statistics={
                statistic: compare(value, statistic, peers[self.position, statistic])
                for statistic, value in self.values.items()
            },
        )


def _position(appearances: Sequence[Appearance]) -> tuple[Position, float | None]:
    role = appearances[0].role
    if role is not Role.DEFENDER:
        return Position(role.value), None

    minutes: Counter[Position] = Counter()
    for appearance in appearances:
        if (
            appearance.lateral_position is not None
            and appearance.minutes >= MIN_MINUTES_FOR_POSITION
            and appearance.touches >= MIN_TOUCHES_FOR_POSITION
        ):
            minutes[_side(appearance.lateral_position)] += appearance.minutes
    if not minutes:
        return Position.CENTRE_BACK, 0.0
    position, played = minutes.most_common(1)[0]
    return position, round(played / minutes.total(), 2)


def _side(lateral_position: float) -> Position:
    if lateral_position <= WIDE_ZONE:
        return Position.LEFT_BACK
    if lateral_position >= 100 - WIDE_ZONE:
        return Position.RIGHT_BACK
    return Position.CENTRE_BACK
