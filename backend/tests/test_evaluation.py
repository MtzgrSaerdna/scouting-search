from dataclasses import replace
from typing import Any

import pytest
from profiles import criteria, profile

from scouting_search.domain.competition import Competition
from scouting_search.domain.evaluation import (
    Language,
    UnsupportedWish,
    compare_filters,
    meets_rule,
    passes_filters,
)
from scouting_search.domain.player import Foot, Position
from scouting_search.domain.search_criteria import StatisticPreference
from scouting_search.domain.statistics import Level, Statistic, StatisticValue

CROSSES = Statistic.CROSSES_PER_90
FOULS = Statistic.FOULS_PER_90


def rule(**levels: str) -> tuple[StatisticPreference, ...]:
    return tuple(StatisticPreference(Statistic(s), Level(level)) for s, level in levels.items())


@pytest.mark.parametrize(
    ("crosses", "fouls", "wanted", "expected"),
    [
        (70, 0, {"crosses_per_90": "high"}, True),
        (69, 0, {"crosses_per_90": "high"}, False),
        (0, 29, {"fouls_per_90": "low"}, True),
        (0, 30, {"fouls_per_90": "low"}, False),
        # Less is asked of each statistic if there are several.
        (50, 49, {"crosses_per_90": "high", "fouls_per_90": "low"}, True),
        (49, 49, {"crosses_per_90": "high", "fouls_per_90": "low"}, False),
        (50, 50, {"crosses_per_90": "high", "fouls_per_90": "low"}, False),
        (99, 0, {"crosses_per_90": "high", "shot_accuracy": "high"}, False),  # is missing
    ],
)
def test_the_rule_applies_the_same_limits_to_every_query(
    crosses: int, fouls: int, wanted: dict[str, str], expected: bool
) -> None:
    player = replace(
        profile(),
        statistics={CROSSES: StatisticValue(1, crosses), FOULS: StatisticValue(1, fouls)},
    )

    assert meets_rule(player, rule(**wanted)) is expected


@pytest.mark.parametrize(
    ("wanted", "expected"),
    [
        ({}, True),
        ({"positions": (Position.RIGHT_BACK, Position.LEFT_BACK)}, True),
        ({"positions": (Position.RIGHT_BACK,)}, False),
        ({"competitions": (Competition.LA_LIGA,)}, False),
        ({"feet": (Foot.RIGHT,)}, False),
        ({"min_age": 25, "max_age": 25}, True),
        ({"max_age": 24}, False),
        ({"min_height_cm": 186}, False),
        ({"max_height_cm": 184}, False),
        ({"min_minutes": 2350}, False),
        ({"max_minutes": 2348}, False),
    ],
)
def test_filters_are_inclusive(wanted: dict[str, Any], expected: bool) -> None:
    assert passes_filters(profile(), criteria(**wanted)) is expected


def test_a_player_of_unknown_height_passes_no_height_filter() -> None:
    player = replace(profile(), player=replace(profile().player, height_cm=None))

    assert passes_filters(player, criteria())
    assert not passes_filters(player, criteria(min_height_cm=150))


def test_filters_are_compared_one_by_one_whatever_their_order() -> None:
    expected = criteria(
        positions=(Position.LEFT_BACK, Position.RIGHT_BACK), feet=(Foot.LEFT,), max_age=22
    )
    found = criteria(
        positions=(Position.RIGHT_BACK, Position.LEFT_BACK), max_age=23, min_minutes=900, style="x"
    )

    comparison = compare_filters(expected, found)

    assert comparison.right == ("positions",)
    assert comparison.wrong == ("max_age",)
    assert comparison.missed == ("feet",)
    assert comparison.invented == ("min_minutes",)
    assert not comparison.all_right
    assert compare_filters(expected, replace(expected, style="Other")).all_right


def test_an_unsupported_wish_is_reported_if_one_of_its_words_appears() -> None:
    wish = UnsupportedWish("Speed", {Language.ENGLISH: ("fast", "pace"), Language.GERMAN: ("x",)})

    assert wish.is_reported_in(("price", "Has PACE"), Language.ENGLISH)
    assert not wish.is_reported_in(("price",), Language.ENGLISH)
    assert not wish.is_reported_in((), Language.ENGLISH)
