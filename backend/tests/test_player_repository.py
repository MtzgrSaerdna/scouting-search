from dataclasses import replace
from datetime import date

import psycopg

from scouting_search.domain.competition import SEASON_2017_18, Competition
from scouting_search.domain.player import Foot, Player, Position
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.statistics import Action, Statistic, StatisticValue
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository

LEFT_BACK = PlayerProfile(
    player=Player(1, "J. Hector", "Jonas Hector", date(1990, 5, 27), "Germany", Foot.LEFT, 185),
    competition=Competition.BUNDESLIGA,
    season=SEASON_2017_18,
    clubs=("Köln", "Mainz 05"),
    position=Position.LEFT_BACK,
    position_share=0.75,
    age=28,
    minutes=1620,
    matches=20,
    totals={Action.CROSSES: 36, Action.GOALS: 2},
    statistics={Statistic.CROSSES_PER_90: StatisticValue(2.0, 64)},
)
MIDFIELDER = replace(
    LEFT_BACK,
    player=Player(2, "X", "X Y", date(1996, 2, 29), "France", None, None),
    position=Position.MIDFIELDER,
    position_share=None,
)


def test_saved_profiles_can_be_read_back(migrated_database_url: str) -> None:
    repository = PostgresPlayerRepository(migrated_database_url)

    repository.replace_profiles([MIDFIELDER, LEFT_BACK])

    assert repository.profiles() == [LEFT_BACK, MIDFIELDER]


def test_a_player_can_have_a_profile_in_several_competitions(migrated_database_url: str) -> None:
    repository = PostgresPlayerRepository(migrated_database_url)
    both = [LEFT_BACK, replace(LEFT_BACK, competition=Competition.SERIE_A)]

    repository.replace_profiles(both)

    assert repository.profiles() == both


def test_saving_again_updates_profiles_and_removes_those_that_are_gone(
    migrated_database_url: str,
) -> None:
    repository = PostgresPlayerRepository(migrated_database_url)
    repository.replace_profiles([LEFT_BACK, MIDFIELDER])
    changed = replace(
        LEFT_BACK, minutes=1710, player=replace(LEFT_BACK.player, full_name="Jonas A. Hector")
    )

    repository.replace_profiles([changed])

    assert repository.profiles() == [changed]


def test_data_that_refers_to_a_profile_survives_saving_it_again(migrated_database_url: str) -> None:
    repository = PostgresPlayerRepository(migrated_database_url)
    repository.replace_profiles([LEFT_BACK])
    with psycopg.connect(migrated_database_url) as connection:
        connection.execute(
            """
            CREATE TABLE note (player_id bigint, competition text, season text,
              FOREIGN KEY (player_id, competition, season) REFERENCES player_profile
              ON DELETE CASCADE)
            """
        )
        connection.execute("INSERT INTO note VALUES (1, 'Bundesliga', '2017/18')")

    repository.replace_profiles([LEFT_BACK])

    with psycopg.connect(migrated_database_url) as connection:
        assert connection.execute("SELECT count(*) FROM note").fetchone() == (1,)
