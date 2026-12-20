"""Ranking the players that pass the filters, and the evidence that can justify the result."""

from collections.abc import Sequence
from dataclasses import dataclass

from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.search_criteria import SearchCriteria, StatisticPreference, Wish
from scouting_search.domain.statistics import Level, Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport

SHORTLIST_LENGTH = 10

WEAKEST_WISH_WEIGHT = 0.5
MEAN_WEIGHT = 0.5
"""How much the weakest wish and the mean of all wishes count. Not tuned, see ADR 0004."""


@dataclass(frozen=True)
class MatchingPlayer:
    """A player who passes the filters."""

    report: SyntheticReport
    similarity: float | None
    """Between the report and the wanted style. Only comparable within one search."""

    @property
    def profile(self) -> PlayerProfile:
        return self.report.profile


@dataclass(frozen=True)
class WishScore:
    total: float
    """The mean of the statistics."""
    statistics: tuple[float, ...]
    """One for each statistic of the wish, in their order."""


@dataclass(frozen=True)
class Score:
    """Why a player is ranked where he is. All values are between 0 and 1, and more is better."""

    total: float
    style: float | None
    """None if no style is wanted. Part of the total only if the style ranks alone."""
    wishes: tuple[WishScore, ...]
    """One for each wish that a statistic covers, in the order of the criteria."""


@dataclass(frozen=True)
class RankedPlayer:
    player: MatchingPlayer
    score: Score


@dataclass(frozen=True)
class StatisticEvidence:
    statistic: Statistic
    value: StatisticValue


type Evidence = StatisticEvidence | Passage


@dataclass(frozen=True)
class Claim:
    text: str
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class Rationale:
    claims: tuple[Claim, ...]


def rank(
    players: Sequence[MatchingPlayer], criteria: SearchCriteria, length: int = SHORTLIST_LENGTH
) -> list[RankedPlayer]:
    """The best players, best first.

    The statistics decide, as percentiles. The style breaks ties, and ranks alone if no statistic
    covers any wish. It counts as the share of the other players whose report is less similar,
    because the similarities themselves are all close together.
    """
    similarities = [p.similarity for p in players if p.similarity is not None]

    def score(player: MatchingPlayer) -> Score:
        style = None
        if player.similarity is not None:
            less_similar = sum(other < player.similarity for other in similarities)
            style = less_similar / max(len(similarities) - 1, 1)
        wishes = tuple(_score_wish(player.profile, wish) for wish in criteria.covered_wishes)
        return Score(_combine(wishes) if wishes else style or 0.0, style, wishes)

    # Those who played more come first if even the style is equal, and the order never varies.
    def order(ranked: RankedPlayer) -> tuple[float, float, int, int, str]:
        profile, score = ranked.player.profile, ranked.score
        # Rounded, because equal points can differ in the last digit of a float.
        total = round(score.total, 9)
        return -total, -(score.style or 0), -profile.minutes, profile.player.id, profile.competition

    return sorted((RankedPlayer(player, score(player)) for player in players), key=order)[:length]


def _score_wish(profile: PlayerProfile, wish: Wish) -> WishScore:
    fits = tuple(_fit(profile, preference) for preference in wish.statistics)
    return WishScore(sum(fits) / len(fits), fits)


def _combine(wishes: Sequence[WishScore]) -> float:
    totals = [wish.total for wish in wishes]
    return WEAKEST_WISH_WEIGHT * min(totals) + MEAN_WEIGHT * sum(totals) / len(totals)


def available_evidence(player: MatchingPlayer, criteria: SearchCriteria) -> list[Evidence]:
    """What a rationale may refer to: the wanted statistics and the passages of the report."""
    statistics = player.profile.statistics
    wanted = dict.fromkeys(preference.statistic for preference in criteria.statistics)
    return [
        *(StatisticEvidence(name, statistics[name]) for name in wanted if name in statistics),
        *player.report.passages,
    ]


def _fit(profile: PlayerProfile, preference: StatisticPreference) -> float:
    """From 0 to 1. A missing statistic is based on too few attempts and never fits."""
    value = profile.statistics.get(preference.statistic)
    if value is None:
        return 0.0
    high = value.percentile / 100
    return high if preference.preferred is Level.HIGH else 1 - high
