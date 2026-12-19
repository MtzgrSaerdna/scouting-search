"""Which actions are counted, and which statistics describe a player in each position."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from scouting_search.domain.player import Position


class Action(StrEnum):
    """Something a player does in a match that is counted."""

    GOALS = "goals"
    SHOTS = "shots"
    SHOTS_ON_TARGET = "shots_on_target"
    ASSISTS = "assists"
    KEY_PASSES = "key_passes"
    """Passes that led to a shot but not to a goal. Those that led to a goal are assists."""

    PASSES = "passes"
    ACCURATE_PASSES = "accurate_passes"
    PROGRESSIVE_PASSES = "progressive_passes"
    """Accurate passes that bring the ball clearly closer to the opponent's goal."""
    LONG_PASSES = "long_passes"
    ACCURATE_LONG_PASSES = "accurate_long_passes"
    THROUGH_BALLS = "through_balls"
    CROSSES = "crosses"
    """Crosses from open play, without corners and free kicks. They count as passes, too."""
    ACCURATE_CROSSES = "accurate_crosses"

    DRIBBLES = "dribbles"
    DRIBBLES_WON = "dribbles_won"
    DRIBBLES_LOST = "dribbles_lost"
    ACCELERATIONS = "accelerations"
    DANGEROUS_LOSSES = "dangerous_losses"

    DEFENSIVE_DUELS = "defensive_duels"
    """Duels on the ground against an opponent with the ball."""
    DEFENSIVE_DUELS_WON = "defensive_duels_won"
    DEFENSIVE_DUELS_LOST = "defensive_duels_lost"
    AERIAL_DUELS = "aerial_duels"
    AERIAL_DUELS_WON = "aerial_duels_won"
    AERIAL_DUELS_LOST = "aerial_duels_lost"
    INTERCEPTIONS = "interceptions"
    SLIDING_TACKLES = "sliding_tackles"
    CLEARANCES = "clearances"
    FOULS = "fouls"

    SAVES = "saves"
    GOALS_CONCEDED = "goals_conceded"
    """Shots on target that the goalkeeper did not save, so without own goals."""
    GOALKEEPER_EXITS = "goalkeeper_exits"


class Statistic(StrEnum):
    """A comparable value: a count per 90 minutes, or a rate in percent."""

    GOALS_PER_90 = "goals_per_90"
    SHOTS_PER_90 = "shots_per_90"
    SHOT_ACCURACY = "shot_accuracy"
    ASSISTS_PER_90 = "assists_per_90"
    KEY_PASSES_PER_90 = "key_passes_per_90"

    PASSES_PER_90 = "passes_per_90"
    PASS_ACCURACY = "pass_accuracy"
    PROGRESSIVE_PASSES_PER_90 = "progressive_passes_per_90"
    LONG_PASSES_PER_90 = "long_passes_per_90"
    LONG_PASS_ACCURACY = "long_pass_accuracy"
    THROUGH_BALLS_PER_90 = "through_balls_per_90"
    CROSSES_PER_90 = "crosses_per_90"
    CROSS_ACCURACY = "cross_accuracy"

    DRIBBLES_PER_90 = "dribbles_per_90"
    DRIBBLE_SUCCESS_RATE = "dribble_success_rate"
    ACCELERATIONS_PER_90 = "accelerations_per_90"
    DANGEROUS_LOSSES_PER_90 = "dangerous_losses_per_90"

    DEFENSIVE_DUELS_PER_90 = "defensive_duels_per_90"
    DEFENSIVE_DUEL_WIN_RATE = "defensive_duel_win_rate"
    AERIAL_DUELS_PER_90 = "aerial_duels_per_90"
    AERIAL_DUEL_WIN_RATE = "aerial_duel_win_rate"
    INTERCEPTIONS_PER_90 = "interceptions_per_90"
    SLIDING_TACKLES_PER_90 = "sliding_tackles_per_90"
    CLEARANCES_PER_90 = "clearances_per_90"
    FOULS_PER_90 = "fouls_per_90"

    SAVES_PER_90 = "saves_per_90"
    SAVE_RATE = "save_rate"
    GOALS_CONCEDED_PER_90 = "goals_conceded_per_90"
    GOALKEEPER_EXITS_PER_90 = "goalkeeper_exits_per_90"

    @property
    def is_rate(self) -> bool:
        """Whether the value is in percent rather than per 90 minutes."""
        return self in _RATES


class Level(StrEnum):
    HIGH = "high"
    LOW = "low"


@dataclass(frozen=True)
class StatisticValue:
    value: float
    percentile: int
    """How many percent of the other profiles in the same position have a lower value, rounded down.

    It says how high the value is, not how good: for fouls or goals conceded, low is better.
    """

    @property
    def is_high(self) -> bool:
        return self.percentile >= 70

    @property
    def is_low(self) -> bool:
        return self.percentile < 30


MIN_ATTEMPTS = 10
"""A rate of fewer attempts says nothing about the player and is left out."""

_PER_90 = {
    Statistic.GOALS_PER_90: Action.GOALS,
    Statistic.SHOTS_PER_90: Action.SHOTS,
    Statistic.ASSISTS_PER_90: Action.ASSISTS,
    Statistic.KEY_PASSES_PER_90: Action.KEY_PASSES,
    Statistic.PASSES_PER_90: Action.PASSES,
    Statistic.PROGRESSIVE_PASSES_PER_90: Action.PROGRESSIVE_PASSES,
    Statistic.LONG_PASSES_PER_90: Action.LONG_PASSES,
    Statistic.THROUGH_BALLS_PER_90: Action.THROUGH_BALLS,
    Statistic.CROSSES_PER_90: Action.CROSSES,
    Statistic.DRIBBLES_PER_90: Action.DRIBBLES,
    Statistic.ACCELERATIONS_PER_90: Action.ACCELERATIONS,
    Statistic.DANGEROUS_LOSSES_PER_90: Action.DANGEROUS_LOSSES,
    Statistic.DEFENSIVE_DUELS_PER_90: Action.DEFENSIVE_DUELS,
    Statistic.AERIAL_DUELS_PER_90: Action.AERIAL_DUELS,
    Statistic.INTERCEPTIONS_PER_90: Action.INTERCEPTIONS,
    Statistic.SLIDING_TACKLES_PER_90: Action.SLIDING_TACKLES,
    Statistic.CLEARANCES_PER_90: Action.CLEARANCES,
    Statistic.FOULS_PER_90: Action.FOULS,
    Statistic.SAVES_PER_90: Action.SAVES,
    Statistic.GOALS_CONCEDED_PER_90: Action.GOALS_CONCEDED,
    Statistic.GOALKEEPER_EXITS_PER_90: Action.GOALKEEPER_EXITS,
}

# The successful actions and everything they are a share of. Duels can end undecided, and those
# are left out.
_RATES: dict[Statistic, tuple[Action, tuple[Action, ...]]] = {
    Statistic.SHOT_ACCURACY: (Action.SHOTS_ON_TARGET, (Action.SHOTS,)),
    Statistic.PASS_ACCURACY: (Action.ACCURATE_PASSES, (Action.PASSES,)),
    Statistic.LONG_PASS_ACCURACY: (Action.ACCURATE_LONG_PASSES, (Action.LONG_PASSES,)),
    Statistic.CROSS_ACCURACY: (Action.ACCURATE_CROSSES, (Action.CROSSES,)),
    Statistic.DRIBBLE_SUCCESS_RATE: (
        Action.DRIBBLES_WON,
        (Action.DRIBBLES_WON, Action.DRIBBLES_LOST),
    ),
    Statistic.DEFENSIVE_DUEL_WIN_RATE: (
        Action.DEFENSIVE_DUELS_WON,
        (Action.DEFENSIVE_DUELS_WON, Action.DEFENSIVE_DUELS_LOST),
    ),
    Statistic.AERIAL_DUEL_WIN_RATE: (
        Action.AERIAL_DUELS_WON,
        (Action.AERIAL_DUELS_WON, Action.AERIAL_DUELS_LOST),
    ),
    Statistic.SAVE_RATE: (Action.SAVES, (Action.SAVES, Action.GOALS_CONCEDED)),
}

_GOALKEEPING_ONLY = {
    Statistic.SAVES_PER_90,
    Statistic.SAVE_RATE,
    Statistic.GOALS_CONCEDED_PER_90,
    Statistic.GOALKEEPER_EXITS_PER_90,
}
_GOALKEEPER = _GOALKEEPING_ONLY | {
    Statistic.PASSES_PER_90,
    Statistic.PASS_ACCURACY,
    Statistic.LONG_PASSES_PER_90,
    Statistic.LONG_PASS_ACCURACY,
}
_OUTFIELD = set(Statistic) - _GOALKEEPING_ONLY


def statistics_for(position: Position) -> list[Statistic]:
    """The statistics that a player in this position can have."""
    relevant = _GOALKEEPER if position is Position.GOALKEEPER else _OUTFIELD
    return [statistic for statistic in Statistic if statistic in relevant]


def measure(
    position: Position, totals: Mapping[Action, int], minutes: int
) -> dict[Statistic, float]:
    """The statistics that describe a player in this position, without rounding."""
    values: dict[Statistic, float] = {}
    for statistic in statistics_for(position):
        if statistic in _PER_90:
            values[statistic] = totals.get(_PER_90[statistic], 0) * 90 / minutes
        else:
            successes, attempts = _RATES[statistic]
            attempted = sum(totals.get(action, 0) for action in attempts)
            if attempted >= MIN_ATTEMPTS:
                values[statistic] = totals.get(successes, 0) * 100 / attempted
    return values


def compare(value: float, statistic: Statistic, peers: Iterable[float]) -> StatisticValue:
    """Rounds a value for display and ranks it among all peers, which include the player."""
    peers = list(peers)
    others = len(peers) - 1
    lower = sum(peer < value for peer in peers)
    return StatisticValue(
        value=round(value, 2 if statistic in _PER_90 else 1),
        percentile=lower * 100 // others if others else 0,
    )
