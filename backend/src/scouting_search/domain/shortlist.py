"""Ranking the players that pass the filters, and the evidence that can justify the result."""

from collections.abc import Sequence
from dataclasses import dataclass

from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.search_criteria import Level, SearchCriteria, StatisticPreference
from scouting_search.domain.statistics import Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport

SHORTLIST_LENGTH = 10

STYLE_WEIGHT = 0.5
STATISTICS_WEIGHT = 0.5
"""How much each part counts if the criteria contain both. A simple starting point: the evaluation
decides whether other weights are better."""


@dataclass(frozen=True)
class Candidate:
    """A player who passes the filters."""

    report: SyntheticReport
    similarity: float | None
    """Between the report and the wanted style. Only comparable within one search."""

    @property
    def profile(self) -> PlayerProfile:
        return self.report.profile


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
    candidates: Sequence[Candidate], criteria: SearchCriteria, length: int = SHORTLIST_LENGTH
) -> list[Candidate]:
    """The best candidates, best first.

    The score combines two values between 0 and 1. The style counts as the share of the other
    candidates whose report is less similar to it, because the similarities themselves are all
    close together. The statistics count as the mean of their percentiles.
    """
    similarities = [c.similarity for c in candidates if c.similarity is not None]

    def score(candidate: Candidate) -> float:
        parts = []
        if candidate.similarity is not None:
            less_similar = sum(other < candidate.similarity for other in similarities)
            parts.append((STYLE_WEIGHT, less_similar / max(len(similarities) - 1, 1)))
        if criteria.statistics:
            fits = [_fit(candidate.profile, preference) for preference in criteria.statistics]
            parts.append((STATISTICS_WEIGHT, sum(fits) / len(fits)))
        total = sum(weight for weight, _ in parts)
        return sum(weight * value for weight, value in parts) / total if total else 0.0

    # Those who played more come first if the score is equal, and the order never varies.
    return sorted(
        candidates,
        key=lambda c: (-score(c), -c.profile.minutes, c.profile.player.id, c.profile.competition),
    )[:length]


def available_evidence(candidate: Candidate, criteria: SearchCriteria) -> list[Evidence]:
    """What a rationale may refer to: the wanted statistics and the passages of the report."""
    statistics = candidate.profile.statistics
    wanted = dict.fromkeys(preference.statistic for preference in criteria.statistics)
    return [
        *(StatisticEvidence(name, statistics[name]) for name in wanted if name in statistics),
        *candidate.report.passages,
    ]


def _fit(profile: PlayerProfile, preference: StatisticPreference) -> float:
    """From 0 to 1. A missing statistic is based on too few attempts and never fits."""
    value = profile.statistics.get(preference.statistic)
    if value is None:
        return 0.0
    high = value.percentile / 100
    return high if preference.preferred is Level.HIGH else 1 - high
