"""Strengths and weaknesses of players, and which of them a report can support."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from scouting_search.domain.statistics import Level, Statistic
from scouting_search.domain.synthetic_report import Passage, SyntheticReport


class Kind(StrEnum):
    STRENGTH = "strength"
    WEAKNESS = "weakness"


class Trait(StrEnum):
    """The controlled vocabulary. VOCABULARY says what each trait means."""

    GOALSCORING = "goalscoring"
    ASSISTING = "assisting"
    CHANCE_CREATION = "chance_creation"
    PROGRESSIVE_PASSING = "progressive_passing"
    THROUGH_BALLS = "through_balls"

    ACCURATE_SHOOTING = "accurate_shooting"
    INACCURATE_SHOOTING = "inaccurate_shooting"
    ACCURATE_PASSING = "accurate_passing"
    INACCURATE_PASSING = "inaccurate_passing"
    ACCURATE_LONG_PASSING = "accurate_long_passing"
    INACCURATE_LONG_PASSING = "inaccurate_long_passing"
    ACCURATE_CROSSING = "accurate_crossing"
    INACCURATE_CROSSING = "inaccurate_crossing"
    SUCCESSFUL_DRIBBLING = "successful_dribbling"
    UNSUCCESSFUL_DRIBBLING = "unsuccessful_dribbling"
    FEW_DANGEROUS_LOSSES = "few_dangerous_losses"
    MANY_DANGEROUS_LOSSES = "many_dangerous_losses"

    WINS_DEFENSIVE_DUELS = "wins_defensive_duels"
    LOSES_DEFENSIVE_DUELS = "loses_defensive_duels"
    WINS_AERIAL_DUELS = "wins_aerial_duels"
    LOSES_AERIAL_DUELS = "loses_aerial_duels"
    FEW_FOULS = "few_fouls"
    MANY_FOULS = "many_fouls"

    HIGH_SAVE_RATE = "high_save_rate"
    LOW_SAVE_RATE = "low_save_rate"


@dataclass(frozen=True)
class Meaning:
    kind: Kind
    statistic: Statistic
    """The only statistic that can support the trait."""
    level: Level
    """What its percentile within the position has to be."""


def _strength(statistic: Statistic, level: Level = Level.HIGH) -> Meaning:
    return Meaning(Kind.STRENGTH, statistic, level)


def _weakness(statistic: Statistic, level: Level = Level.LOW) -> Meaning:
    return Meaning(Kind.WEAKNESS, statistic, level)


VOCABULARY: Mapping[Trait, Meaning] = {
    # What a player contributes. Contributing little can be due to his task, so it is no weakness.
    Trait.GOALSCORING: _strength(Statistic.GOALS_PER_90),
    Trait.ASSISTING: _strength(Statistic.ASSISTS_PER_90),
    Trait.CHANCE_CREATION: _strength(Statistic.KEY_PASSES_PER_90),
    Trait.PROGRESSIVE_PASSING: _strength(Statistic.PROGRESSIVE_PASSES_PER_90),
    Trait.THROUGH_BALLS: _strength(Statistic.THROUGH_BALLS_PER_90),
    # How well it works
    Trait.ACCURATE_SHOOTING: _strength(Statistic.SHOT_ACCURACY),
    Trait.INACCURATE_SHOOTING: _weakness(Statistic.SHOT_ACCURACY),
    Trait.ACCURATE_PASSING: _strength(Statistic.PASS_ACCURACY),
    Trait.INACCURATE_PASSING: _weakness(Statistic.PASS_ACCURACY),
    Trait.ACCURATE_LONG_PASSING: _strength(Statistic.LONG_PASS_ACCURACY),
    Trait.INACCURATE_LONG_PASSING: _weakness(Statistic.LONG_PASS_ACCURACY),
    Trait.ACCURATE_CROSSING: _strength(Statistic.CROSS_ACCURACY),
    Trait.INACCURATE_CROSSING: _weakness(Statistic.CROSS_ACCURACY),
    Trait.SUCCESSFUL_DRIBBLING: _strength(Statistic.DRIBBLE_SUCCESS_RATE),
    Trait.UNSUCCESSFUL_DRIBBLING: _weakness(Statistic.DRIBBLE_SUCCESS_RATE),
    Trait.WINS_DEFENSIVE_DUELS: _strength(Statistic.DEFENSIVE_DUEL_WIN_RATE),
    Trait.LOSES_DEFENSIVE_DUELS: _weakness(Statistic.DEFENSIVE_DUEL_WIN_RATE),
    Trait.WINS_AERIAL_DUELS: _strength(Statistic.AERIAL_DUEL_WIN_RATE),
    Trait.LOSES_AERIAL_DUELS: _weakness(Statistic.AERIAL_DUEL_WIN_RATE),
    Trait.HIGH_SAVE_RATE: _strength(Statistic.SAVE_RATE),
    Trait.LOW_SAVE_RATE: _weakness(Statistic.SAVE_RATE),
    # Low is good
    Trait.FEW_DANGEROUS_LOSSES: _strength(Statistic.DANGEROUS_LOSSES_PER_90, Level.LOW),
    Trait.MANY_DANGEROUS_LOSSES: _weakness(Statistic.DANGEROUS_LOSSES_PER_90, Level.HIGH),
    Trait.FEW_FOULS: _strength(Statistic.FOULS_PER_90, Level.LOW),
    Trait.MANY_FOULS: _weakness(Statistic.FOULS_PER_90, Level.HIGH),
}
"""Statistics that only show activity, such as crosses, interceptions or saves, are missing on
purpose: how often a player does something depends on his task and his team, and is not good or bad
in itself. The same goes for goals conceded."""


@dataclass(frozen=True)
class FoundTrait:
    trait: Trait
    passage: int
    """The number of the passage that supports the trait. The first passage has number 1."""


@dataclass(frozen=True)
class PlayerTraits:
    """What was extracted from a report. Can be empty."""

    report: SyntheticReport
    """Exactly as it was when the traits were extracted."""
    traits: tuple[FoundTrait, ...]
    model: str
    """The language model that extracted the traits."""
    cost_usd: Decimal
    """What the extraction cost, including rejected answers."""

    def evidence(self, found: FoundTrait) -> Passage:
        return self.report.passages[found.passage - 1]


def find_trait_problems(traits: Sequence[FoundTrait], report: SyntheticReport) -> list[str]:
    """Why these traits must not be linked to the report. Empty if they may.

    Whether the words of the passage express the trait cannot be checked here, only whether it is
    about the right statistic and whether that has the right level.
    """
    problems = [problem for found in traits for problem in _problems(found, report)]
    counts = Counter(found.trait for found in traits)
    problems += [f"{trait} is listed more than once" for trait, n in counts.items() if n > 1]
    return problems


def _problems(found: FoundTrait, report: SyntheticReport) -> Iterable[str]:
    if not 1 <= found.passage <= len(report.passages):
        yield f"{found.trait} refers to passage {found.passage}, which does not exist"
        return
    meaning = VOCABULARY[found.trait]
    statistic = meaning.statistic
    if statistic not in report.passages[found.passage - 1].statistics:
        yield f"{found.trait} is not supported: passage {found.passage} does not cite {statistic}"
        return
    value = report.profile.statistics[statistic]
    if not (value.is_high if meaning.level is Level.HIGH else value.is_low):
        yield f"{found.trait} is not supported: {statistic} is not {meaning.level} for the position"
