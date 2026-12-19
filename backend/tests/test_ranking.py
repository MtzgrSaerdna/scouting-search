from dataclasses import replace
from decimal import Decimal

import pytest
from profiles import criteria, profile

from scouting_search.domain.search_criteria import StatisticPreference
from scouting_search.domain.shortlist import MatchingPlayer, RankedPlayer, rank
from scouting_search.domain.statistics import Level, Statistic, StatisticValue
from scouting_search.domain.synthetic_report import SyntheticReport

MANY_CROSSES = StatisticPreference(Statistic.CROSSES_PER_90, Level.HIGH)
FEW_FOULS = StatisticPreference(Statistic.FOULS_PER_90, Level.LOW)


def player(
    player_id: int, similarity: float | None = None, **percentiles: int | None
) -> MatchingPlayer:
    statistics = {
        Statistic(name): StatisticValue(1.0, percentile)
        for name, percentile in percentiles.items()
        if percentile is not None
    }
    described = replace(profile(player_id), statistics=statistics)
    return MatchingPlayer(SyntheticReport(described, (), "fake", Decimal(0)), similarity)


def ids(ranking: list[RankedPlayer]) -> list[int]:
    return [ranked.player.profile.player.id for ranked in ranking]


def test_players_with_high_values_come_first_if_high_is_wanted() -> None:
    players = [player(1, crosses_per_90=20), player(2, crosses_per_90=90)]

    assert ids(rank(players, criteria(statistics=(MANY_CROSSES,)))) == [2, 1]


def test_players_with_low_values_come_first_if_low_is_wanted() -> None:
    players = [player(1, fouls_per_90=90), player(2, fouls_per_90=20)]

    assert ids(rank(players, criteria(statistics=(FEW_FOULS,)))) == [2, 1]


def test_a_missing_statistic_does_not_count_as_low() -> None:
    players = [player(1), player(2, fouls_per_90=70)]

    assert ids(rank(players, criteria(statistics=(FEW_FOULS,)))) == [2, 1]


def test_without_statistics_the_style_decides() -> None:
    players = [player(1, 0.80), player(2, 0.82), player(3, 0.81)]

    assert ids(rank(players, criteria(style="crosses a lot"))) == [2, 3, 1]


def test_style_and_statistics_count_equally_although_similarities_are_close_together() -> None:
    wanted = criteria(style="crosses a lot", statistics=(MANY_CROSSES,))
    players = [
        player(1, 0.800, crosses_per_90=90),  # least similar of three: 0.45
        player(2, 0.801, crosses_per_90=60),  # more similar than one of two others: 0.55
        player(3, 0.802, crosses_per_90=5),  # most similar: 0.525
    ]

    assert ids(rank(players, wanted)) == [2, 3, 1]


def test_equal_players_are_ordered_by_minutes() -> None:
    regular = player(2)
    substitute = player(1)
    substitute = replace(
        substitute,
        report=replace(substitute.report, profile=replace(substitute.profile, minutes=900)),
    )

    assert ids(rank([substitute, regular], criteria())) == [2, 1]


def test_the_shortlist_has_at_most_ten_players() -> None:
    assert len(rank([player(number) for number in range(1, 13)], criteria())) == 10


def test_the_score_shows_what_it_consists_of() -> None:
    wanted = criteria(style="crosses a lot", statistics=(MANY_CROSSES, FEW_FOULS))
    players = [player(1, 0.8, crosses_per_90=90, fouls_per_90=70), player(2, 0.9)]

    second, first = rank(players, wanted)

    assert first.score.style == 0
    assert first.score.statistics == pytest.approx((0.9, 0.3))
    assert first.score.total == pytest.approx(0.3)
    assert second.score.style == 1
    assert second.score.statistics == (0, 0)
    assert second.score.total == 0.5
