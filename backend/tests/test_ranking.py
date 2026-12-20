from dataclasses import replace
from decimal import Decimal

import pytest
from profiles import criteria, profile

from scouting_search.domain.search_criteria import StatisticPreference, Wish
from scouting_search.domain.shortlist import MatchingPlayer, RankedPlayer, rank
from scouting_search.domain.statistics import Level, Statistic, StatisticValue
from scouting_search.domain.synthetic_report import SyntheticReport

MANY_CROSSES = StatisticPreference(Statistic.CROSSES_PER_90, Level.HIGH)
FEW_FOULS = StatisticPreference(Statistic.FOULS_PER_90, Level.LOW)
MANY_PASSES = StatisticPreference(Statistic.PASSES_PER_90, Level.HIGH)
CROSSES_A_LOT = Wish("crosses a lot", (MANY_CROSSES,))
RARELY_FOULS = Wish("rarely fouls", (FEW_FOULS,))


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

    assert ids(rank(players, criteria(wishes=(CROSSES_A_LOT,)))) == [2, 1]


def test_players_with_low_values_come_first_if_low_is_wanted() -> None:
    players = [player(1, fouls_per_90=90), player(2, fouls_per_90=20)]

    assert ids(rank(players, criteria(wishes=(RARELY_FOULS,)))) == [2, 1]


def test_a_missing_statistic_does_not_count_as_low() -> None:
    players = [player(1), player(2, fouls_per_90=70)]

    assert ids(rank(players, criteria(wishes=(RARELY_FOULS,)))) == [2, 1]


def test_without_statistics_the_style_decides() -> None:
    players = [player(1, 0.80), player(2, 0.82), player(3, 0.81)]

    assert ids(rank(players, criteria(style="crosses a lot"))) == [2, 3, 1]


def test_a_strength_does_not_make_up_for_a_wish_that_is_not_met() -> None:
    players = [
        player(1, crosses_per_90=99, fouls_per_90=70),  # fits 0.99 and 0.30
        player(2, crosses_per_90=60, fouls_per_90=40),  # fits 0.60 and 0.60
    ]

    assert ids(rank(players, criteria(wishes=(CROSSES_A_LOT, RARELY_FOULS)))) == [2, 1]


def test_the_other_wishes_count_as_well() -> None:
    players = [
        player(1, crosses_per_90=50, fouls_per_90=50),
        player(2, crosses_per_90=90, fouls_per_90=52),  # the weakest wish is slightly weaker
    ]

    assert ids(rank(players, criteria(wishes=(CROSSES_A_LOT, RARELY_FOULS)))) == [2, 1]


def test_the_style_only_breaks_ties() -> None:
    wanted = criteria(style="crosses a lot", wishes=(CROSSES_A_LOT,))
    players = [
        player(1, 0.80, crosses_per_90=61),
        player(2, 0.81, crosses_per_90=60),
        player(3, 0.82, crosses_per_90=60),
    ]

    assert ids(rank(players, wanted)) == [1, 3, 2]


def test_equal_points_are_a_tie_however_they_come_about() -> None:
    both = Wish("is involved in the build-up", (MANY_CROSSES, MANY_PASSES))
    players = [
        player(1, 0.80, crosses_per_90=70, passes_per_90=10),
        player(2, 0.81, crosses_per_90=60, passes_per_90=20),
        player(3, 0.82, crosses_per_90=50, passes_per_90=30),
    ]

    assert ids(rank(players, criteria(style="build-up", wishes=(both,)))) == [3, 2, 1]


def test_the_style_ranks_alone_if_no_statistic_covers_any_wish() -> None:
    players = [player(1, 0.80), player(2, 0.82), player(3, 0.81)]
    wanted = criteria(style="composed on the ball", wishes=(Wish("composed on the ball", ()),))

    ranking = rank(players, wanted)

    assert ids(ranking) == [2, 3, 1]
    assert [ranked.score.total for ranked in ranking] == [1, 0.5, 0]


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
    build_up = Wish("is involved in the build-up", (MANY_PASSES, FEW_FOULS))
    wanted = criteria(style="crosses a lot", wishes=(CROSSES_A_LOT, build_up))
    players = [
        player(1, 0.8, crosses_per_90=90, passes_per_90=70, fouls_per_90=70),
        player(2, 0.9, crosses_per_90=90, passes_per_90=20),
    ]

    first, second = rank(players, wanted)

    assert first.score.style == 0
    assert [wish.statistics for wish in first.score.wishes] == [
        pytest.approx((0.9,)),
        pytest.approx((0.7, 0.3)),
    ]
    assert [wish.total for wish in first.score.wishes] == pytest.approx([0.9, 0.5])
    assert first.score.total == pytest.approx(0.6)  # half of 0.5, and half of the mean 0.7
    assert second.score.style == 1
    assert second.score.wishes[1].statistics == pytest.approx((0.2, 0))  # fouls are missing
    assert second.score.total == pytest.approx(0.3)  # half of 0.1, and half of the mean 0.5
