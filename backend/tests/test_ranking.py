from dataclasses import replace
from decimal import Decimal

from profiles import criteria, profile

from scouting_search.domain.search_criteria import StatisticPreference
from scouting_search.domain.shortlist import Candidate, rank
from scouting_search.domain.statistics import Level, Statistic, StatisticValue
from scouting_search.domain.synthetic_report import SyntheticReport

MANY_CROSSES = StatisticPreference(Statistic.CROSSES_PER_90, Level.HIGH)
FEW_FOULS = StatisticPreference(Statistic.FOULS_PER_90, Level.LOW)


def candidate(
    player_id: int, similarity: float | None = None, **percentiles: int | None
) -> Candidate:
    statistics = {
        Statistic(name): StatisticValue(1.0, percentile)
        for name, percentile in percentiles.items()
        if percentile is not None
    }
    described = replace(profile(player_id), statistics=statistics)
    return Candidate(SyntheticReport(described, (), "fake", Decimal(0)), similarity)


def ids(candidates: list[Candidate]) -> list[int]:
    return [candidate.profile.player.id for candidate in candidates]


def test_players_with_high_values_come_first_if_high_is_wanted() -> None:
    candidates = [candidate(1, crosses_per_90=20), candidate(2, crosses_per_90=90)]

    assert ids(rank(candidates, criteria(statistics=(MANY_CROSSES,)))) == [2, 1]


def test_players_with_low_values_come_first_if_low_is_wanted() -> None:
    candidates = [candidate(1, fouls_per_90=90), candidate(2, fouls_per_90=20)]

    assert ids(rank(candidates, criteria(statistics=(FEW_FOULS,)))) == [2, 1]


def test_a_missing_statistic_does_not_count_as_low() -> None:
    candidates = [candidate(1), candidate(2, fouls_per_90=70)]

    assert ids(rank(candidates, criteria(statistics=(FEW_FOULS,)))) == [2, 1]


def test_without_statistics_the_style_decides() -> None:
    candidates = [candidate(1, 0.80), candidate(2, 0.82), candidate(3, 0.81)]

    assert ids(rank(candidates, criteria(style="crosses a lot"))) == [2, 3, 1]


def test_style_and_statistics_count_equally_although_similarities_are_close_together() -> None:
    wanted = criteria(style="crosses a lot", statistics=(MANY_CROSSES,))
    candidates = [
        candidate(1, 0.800, crosses_per_90=90),  # least similar of three: 0.45
        candidate(2, 0.801, crosses_per_90=60),  # more similar than one of two others: 0.55
        candidate(3, 0.802, crosses_per_90=5),  # most similar: 0.525
    ]

    assert ids(rank(candidates, wanted)) == [2, 3, 1]


def test_equal_players_are_ordered_by_minutes() -> None:
    regular = candidate(2)
    substitute = candidate(1)
    substitute = replace(
        substitute,
        report=replace(substitute.report, profile=replace(substitute.profile, minutes=900)),
    )

    assert ids(rank([substitute, regular], criteria())) == [2, 1]


def test_the_shortlist_has_at_most_ten_players() -> None:
    assert len(rank([candidate(number) for number in range(1, 13)], criteria())) == 10
