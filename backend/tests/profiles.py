"""Builds player profiles and search criteria for tests."""

from datetime import date
from typing import Any

from scouting_search.domain.competition import SEASON_2017_18, Competition
from scouting_search.domain.player import Foot, Player, Position
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.search_criteria import SearchCriteria
from scouting_search.domain.statistics import Statistic, StatisticValue


def profile(
    player_id: int = 1,
    position: Position = Position.LEFT_BACK,
    competition: Competition = Competition.BUNDESLIGA,
    age: int = 25,
) -> PlayerProfile:
    return PlayerProfile(
        player=Player(
            player_id,
            f"F. Secretname{player_id}",
            f"First Secretname{player_id}",
            date(1993, 1, 1),
            "Iceland",
            Foot.LEFT,
            185,
        ),
        competition=competition,
        season=SEASON_2017_18,
        clubs=("Secretclub",),
        position=position,
        position_share=None,
        age=age,
        minutes=2349,
        matches=29,
        totals={},
        statistics={
            Statistic.CROSSES_PER_90: StatisticValue(3.21, 81),
            Statistic.CROSS_ACCURACY: StatisticValue(34.5, 72),
            Statistic.PASS_ACCURACY: StatisticValue(90.0, 52),
            Statistic.FOULS_PER_90: StatisticValue(0.84, 8),
        },
    )


def criteria(**values: Any) -> SearchCriteria:
    """Search criteria without any restriction, except for those given."""
    unrestricted: dict[str, Any] = {
        "positions": (),
        "competitions": (),
        "feet": (),
        "min_age": None,
        "max_age": None,
        "min_height_cm": None,
        "max_height_cm": None,
        "min_minutes": None,
        "max_minutes": None,
        "style": "",
        "statistics": (),
        "not_applied": (),
    }
    return SearchCriteria(**unrestricted | values)
