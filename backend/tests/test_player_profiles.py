from collections.abc import Iterable, Mapping
from datetime import date

import pytest

from scouting_search.domain.competition import SEASON_2017_18, Competition
from scouting_search.domain.player import Foot, Player, Position, Role
from scouting_search.domain.player_profile import Appearance, PlayerProfile, build_profiles
from scouting_search.domain.statistics import Action, Statistic

LEFT, CENTRE, RIGHT = 10.0, 50.0, 90.0


def player(player_id: int = 1, birth_date: date = date(1995, 1, 1)) -> Player:
    return Player(
        id=player_id,
        name=f"P. {player_id}",
        full_name=f"Player {player_id}",
        birth_date=birth_date,
        nationality="Germany",
        foot=Foot.LEFT,
        height_cm=180,
    )


def appearances(
    who: Player,
    minutes: int = 900,
    actions: Mapping[Action, int] | None = None,
    *,
    role: Role = Role.DEFENDER,
    club: str = "Köln",
    competition: Competition = Competition.BUNDESLIGA,
    lateral_position: float | None = CENTRE,
) -> list[Appearance]:
    """Full matches and a rest that add up to the minutes, with all actions in the first match."""
    lengths = [90] * (minutes // 90) + ([minutes % 90] if minutes % 90 else [])
    return [
        Appearance(
            player=who,
            role=role,
            club=club,
            competition=competition,
            season=SEASON_2017_18,
            minutes=length,
            actions=(actions or {}) if number == 0 else {},
            touches=50,
            lateral_position=lateral_position,
        )
        for number, length in enumerate(lengths)
    ]


def only(profiles: Iterable[PlayerProfile]) -> PlayerProfile:
    (profile,) = profiles
    return profile


def test_statistics_are_totals_and_values_per_90_minutes() -> None:
    profile = only(build_profiles(appearances(player(), 1350, {Action.CROSSES: 50})))

    assert profile.minutes == 1350
    assert profile.matches == 15
    assert profile.totals[Action.CROSSES] == 50
    assert profile.statistics[Statistic.CROSSES_PER_90].value == 3.33


def test_only_players_with_at_least_900_minutes_get_a_profile() -> None:
    profiles = build_profiles(
        [*appearances(player(1), 899), *appearances(player(2), 900), *appearances(player(3), 901)]
    )

    assert {profile.player.id for profile in profiles} == {2, 3}


def test_clubs_within_a_competition_share_one_profile() -> None:
    profile = only(
        build_profiles(
            [
                *appearances(player(), 450, {Action.PASSES: 10}, club="Köln"),
                *appearances(player(), 450, {Action.PASSES: 20}, club="Mainz 05"),
            ]
        )
    )

    assert profile.clubs == ("Köln", "Mainz 05")
    assert profile.totals[Action.PASSES] == 30


def test_competitions_are_not_added_up() -> None:
    both = [
        *appearances(player(), 900, competition=Competition.BUNDESLIGA),
        *appearances(player(), 899, competition=Competition.SERIE_A),
    ]

    assert only(build_profiles(both)).competition == Competition.BUNDESLIGA


@pytest.mark.parametrize(
    ("birth_date", "age"),
    [
        (date(1995, 6, 30), 23),
        (date(1995, 7, 1), 22),
        (date(1996, 2, 29), 22),
    ],
)
def test_age_is_calculated_on_30_june_2018(birth_date: date, age: int) -> None:
    profile = only(build_profiles(appearances(player(birth_date=birth_date))))

    assert profile.age == age


def test_rates_are_percentages_of_attempts() -> None:
    profile = only(
        build_profiles(
            appearances(player(), actions={Action.PASSES: 300, Action.ACCURATE_PASSES: 250})
        )
    )

    assert profile.statistics[Statistic.PASS_ACCURACY].value == 83.3


def test_duel_win_rates_leave_out_undecided_duels() -> None:
    actions = {Action.AERIAL_DUELS: 20, Action.AERIAL_DUELS_WON: 6, Action.AERIAL_DUELS_LOST: 6}

    profile = only(build_profiles(appearances(player(), actions=actions)))

    assert profile.statistics[Statistic.AERIAL_DUEL_WIN_RATE].value == 50
    assert profile.statistics[Statistic.AERIAL_DUELS_PER_90].value == 2


def test_rates_need_ten_attempts_to_mean_something() -> None:
    profiles = build_profiles(
        [
            *appearances(player(1), actions={Action.CROSSES: 9, Action.ACCURATE_CROSSES: 9}),
            *appearances(player(2), actions={Action.CROSSES: 10, Action.ACCURATE_CROSSES: 2}),
        ]
    )

    accuracy = {p.player.id: p.statistics.get(Statistic.CROSS_ACCURACY) for p in profiles}
    assert accuracy[1] is None
    assert accuracy[2] is not None
    assert accuracy[2].value == 20


def test_percentile_is_the_share_of_the_other_players_with_a_lower_value() -> None:
    crosses = {1: 0, 2: 0, 3: 10, 4: 20}
    profiles = build_profiles(
        appearance
        for player_id, total in crosses.items()
        for appearance in appearances(player(player_id), actions={Action.CROSSES: total})
    )

    percentiles = {p.player.id: p.statistics[Statistic.CROSSES_PER_90].percentile for p in profiles}
    assert percentiles == {1: 0, 2: 0, 3: 66, 4: 100}


def test_percentiles_compare_only_profiles_in_the_same_position() -> None:
    profiles = build_profiles(
        [
            *appearances(player(1), lateral_position=LEFT, actions={Action.CROSSES: 50}),
            *appearances(player(2), lateral_position=LEFT, actions={Action.CROSSES: 40}),
            *appearances(player(3), lateral_position=CENTRE, actions={Action.CROSSES: 2}),
            *appearances(player(4), lateral_position=CENTRE, actions={Action.CROSSES: 1}),
            *appearances(player(5), 899, lateral_position=LEFT, actions={Action.CROSSES: 10}),
        ]
    )

    percentiles = {p.player.id: p.statistics[Statistic.CROSSES_PER_90].percentile for p in profiles}
    assert percentiles == {1: 100, 2: 0, 3: 100, 4: 0}


@pytest.mark.parametrize(
    ("lateral_position", "position"),
    [
        (20, Position.LEFT_BACK),
        (21, Position.CENTRE_BACK),
        (79, Position.CENTRE_BACK),
        (80, Position.RIGHT_BACK),
    ],
)
def test_defenders_are_split_by_the_side_they_play_on(
    lateral_position: float, position: Position
) -> None:
    profile = only(build_profiles(appearances(player(), lateral_position=lateral_position)))

    assert profile.position == position


def test_a_defender_gets_the_position_played_for_the_most_minutes_and_its_share() -> None:
    profile = only(
        build_profiles(
            [
                *appearances(player(), 900, lateral_position=LEFT),
                *appearances(player(), 300, lateral_position=CENTRE),
            ]
        )
    )

    assert profile.position == Position.LEFT_BACK
    assert profile.position_share == 0.75


def test_short_or_quiet_matches_do_not_decide_the_position() -> None:
    long_matches = appearances(player(), 900, lateral_position=CENTRE)
    short_matches = [
        appearance
        for _ in range(40)
        for appearance in appearances(player(), 29, lateral_position=LEFT)
    ]

    profile = only(build_profiles([*long_matches, *short_matches]))

    assert profile.position == Position.CENTRE_BACK
    assert profile.position_share == 1


def test_other_roles_are_positions_already() -> None:
    profile = only(build_profiles(appearances(player(), role=Role.MIDFIELDER)))

    assert profile.position == Position.MIDFIELDER
    assert profile.position_share is None


def test_goalkeepers_are_described_by_goalkeeping_and_outfield_players_are_not() -> None:
    keeper, defender = build_profiles(
        [
            *appearances(player(1), role=Role.GOALKEEPER, actions={Action.SAVES: 30}),
            *appearances(player(2)),
        ]
    )

    assert keeper.statistics[Statistic.SAVES_PER_90].value == 3
    assert Statistic.CROSSES_PER_90 not in keeper.statistics
    assert Statistic.SAVES_PER_90 not in defender.statistics
