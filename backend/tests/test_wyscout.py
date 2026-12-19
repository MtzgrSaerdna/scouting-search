from datetime import date
from pathlib import Path

import pytest
import wyscout_files as files

from scouting_search.domain.competition import SEASON_2017_18, Competition
from scouting_search.domain.player import Foot, Player, Role
from scouting_search.domain.player_profile import Appearance
from scouting_search.domain.statistics import Action
from scouting_search.infrastructure.wyscout import WyscoutOpenDataset

KOELN, MAINZ = files.team(10, "Köln"), files.team(20, "Mainz 05")


def appearances(
    directory: Path,
    matches: list[files.JSON],
    events: list[files.JSON] | None = None,
    players: list[files.JSON] | None = None,
) -> list[Appearance]:
    files.write_dataset(
        directory,
        players or [files.player(player_id) for player_id in range(1, 6)],
        [KOELN, MAINZ],
        {"Germany": matches},
        {"Germany": events or []},
    )
    return list(WyscoutOpenDataset(directory).appearances())


def actions_of(directory: Path, *events: files.JSON) -> dict[Action, int]:
    match = files.match(1, 10, [files.squad_member(1)])
    (appearance,) = appearances(directory, [match], list(events))
    return dict(appearance.actions)


def test_master_data_is_decoded_and_cleaned(tmp_path: Path) -> None:
    raw = files.player(
        1,
        "GK",
        firstName="Jóhann Berg ",
        lastName="Guðmunds\u00adson",
        shortName="J. Guðmunds\u00adson",
        birthDate="1990-10-27",
        foot="right",
        height=186,
    )
    (appearance,) = appearances(
        tmp_path, [files.match(1, 10, [files.squad_member(1)])], players=[raw]
    )

    assert appearance.player == Player(
        id=1,
        name="J. Guðmundsson",
        full_name="Jóhann Berg Guðmundsson",
        birth_date=date(1990, 10, 27),
        nationality="Germany",
        foot=Foot.RIGHT,
        height_cm=186,
    )
    assert appearance.role == Role.GOALKEEPER
    assert appearance.club == "Köln"
    assert appearance.competition == Competition.BUNDESLIGA
    assert appearance.season == SEASON_2017_18


@pytest.mark.parametrize("foot", ["", "null"])
def test_unknown_foot_and_height_are_missing(tmp_path: Path, foot: str) -> None:
    (appearance,) = appearances(
        tmp_path,
        [files.match(1, 10, [files.squad_member(1)])],
        players=[files.player(1, foot=foot, height=0)],
    )

    assert appearance.player.foot is None
    assert appearance.player.height_cm is None


def test_minutes_follow_from_lineup_substitutions_and_red_cards(tmp_path: Path) -> None:
    match = files.match(
        1,
        10,
        lineup=[files.squad_member(1), files.squad_member(2), files.squad_member(3, 85)],
        bench=[files.squad_member(4), files.squad_member(5)],
        substitutions=[files.substitution(60, player_in=4, player_out=2)],
    )

    minutes = {a.player.id: a.minutes for a in appearances(tmp_path, [match])}

    assert minutes == {1: 90, 2: 60, 3: 85, 4: 30}


def test_stoppage_time_is_not_counted_and_a_player_can_leave_without_replacement(
    tmp_path: Path,
) -> None:
    match = files.match(
        1,
        10,
        lineup=[files.squad_member(1), files.squad_member(2, 94), files.squad_member(3)],
        bench=[files.squad_member(4)],
        substitutions=[
            files.substitution(92, player_in=4, player_out=1),
            files.substitution(70, player_in=0, player_out=3),
        ],
    )

    minutes = {a.player.id: a.minutes for a in appearances(tmp_path, [match])}

    assert minutes == {1: 90, 2: 90, 3: 70, 4: 0}


def test_matches_are_read_in_chronological_order(tmp_path: Path) -> None:
    later = files.match(1, 20, [files.squad_member(1)], date="2018-02-01 13:30:00")
    earlier = files.match(2, 10, [files.squad_member(1)], date="2017-09-01 13:30:00")

    assert [a.club for a in appearances(tmp_path, [later, earlier])] == ["Köln", "Mainz 05"]


@pytest.mark.parametrize(
    ("event", "actions"),
    [
        pytest.param((8, 85, 1801), {Action.PASSES: 1, Action.ACCURATE_PASSES: 1}, id="pass"),
        pytest.param((8, 85, 1802), {Action.PASSES: 1}, id="inaccurate pass"),
        pytest.param(
            (8, 80, 301, 1801),
            {
                Action.PASSES: 1,
                Action.ACCURATE_PASSES: 1,
                Action.CROSSES: 1,
                Action.ACCURATE_CROSSES: 1,
                Action.ASSISTS: 1,
            },
            id="cross that leads to a goal",
        ),
        pytest.param(
            (8, 83, 1802), {Action.PASSES: 1, Action.LONG_PASSES: 1}, id="inaccurate high pass"
        ),
        pytest.param(
            (8, 84, 1801),
            {
                Action.PASSES: 1,
                Action.ACCURATE_PASSES: 1,
                Action.LONG_PASSES: 1,
                Action.ACCURATE_LONG_PASSES: 1,
            },
            id="launch",
        ),
        pytest.param(
            (8, 86, 901, 302, 1801),
            {
                Action.PASSES: 1,
                Action.ACCURATE_PASSES: 1,
                Action.THROUGH_BALLS: 1,
                Action.KEY_PASSES: 1,
            },
            id="through ball that leads to a shot",
        ),
        pytest.param((3, 30, 302, 1801), {Action.KEY_PASSES: 1}, id="corner that leads to a shot"),
        pytest.param(
            (10, 100, 101, 1801),
            {Action.SHOTS: 1, Action.SHOTS_ON_TARGET: 1, Action.GOALS: 1},
            id="goal",
        ),
        pytest.param((10, 100, 1802), {Action.SHOTS: 1}, id="shot off target"),
        pytest.param(
            (3, 35, 101, 1801),
            {Action.SHOTS: 1, Action.SHOTS_ON_TARGET: 1, Action.GOALS: 1},
            id="goal from a penalty",
        ),
        pytest.param(
            (9, 90, 101, 1802), {Action.GOALS_CONCEDED: 1}, id="goal from the keeper's view"
        ),
        pytest.param((9, 91, 1801), {Action.SAVES: 1}, id="save"),
        pytest.param((4, 40), {Action.GOALKEEPER_EXITS: 1}, id="goalkeeper leaves the line"),
        pytest.param((8, 85, 102, 1802), {Action.PASSES: 1}, id="own goal"),
        pytest.param(
            (1, 10, 703, 1801),
            {Action.AERIAL_DUELS: 1, Action.AERIAL_DUELS_WON: 1},
            id="aerial duel won",
        ),
        pytest.param(
            (1, 12, 701, 1802),
            {Action.DEFENSIVE_DUELS: 1, Action.DEFENSIVE_DUELS_LOST: 1},
            id="defensive duel lost",
        ),
        pytest.param((1, 12, 702, 1801), {Action.DEFENSIVE_DUELS: 1}, id="undecided duel"),
        pytest.param(
            (1, 12, 503, 1601, 1802),
            {Action.DEFENSIVE_DUELS: 1, Action.SLIDING_TACKLES: 1},
            id="sliding tackle against a dribble",
        ),
        pytest.param(
            (1, 11, 504, 703, 1801),
            {Action.DRIBBLES: 1, Action.DRIBBLES_WON: 1},
            id="dribble past an opponent",
        ),
        pytest.param((1, 11, 703, 1801), {}, id="attacking duel without a dribble"),
        pytest.param((7, 72, 1401, 1801), {Action.INTERCEPTIONS: 1}, id="interception"),
        pytest.param((7, 71, 1801), {Action.CLEARANCES: 1}, id="clearance"),
        pytest.param((7, 70, 1801), {Action.ACCELERATIONS: 1}, id="acceleration"),
        pytest.param((7, 72, 2001, 1802), {Action.DANGEROUS_LOSSES: 1}, id="dangerous loss"),
        pytest.param((2, 20), {Action.FOULS: 1}, id="foul"),
        pytest.param((2, 24), {}, id="protest, which is no foul on an opponent"),
        pytest.param((6, ""), {}, id="offside"),
    ],
)
def test_events_are_counted_as_actions(
    tmp_path: Path, event: tuple[int, int | str, *tuple[int, ...]], actions: dict[Action, int]
) -> None:
    assert actions_of(tmp_path, files.event(1, 1, *event)) == actions


@pytest.mark.parametrize(
    ("start", "end", "accurate", "progressive"),
    [
        pytest.param((20, 50), (45, 50), True, False, id="26 m within the own half"),
        pytest.param((10, 50), (45, 50), True, True, id="37 m within the own half"),
        pytest.param((45, 50), (55, 50), True, False, id="10 m into the other half"),
        pytest.param((40, 50), (60, 50), True, True, id="21 m into the other half"),
        pytest.param((60, 50), (65, 50), True, False, id="5 m within the other half"),
        pytest.param((60, 50), (75, 50), True, True, id="16 m within the other half"),
        pytest.param((95, 0), (95, 45), True, True, id="from the wing to the goal area"),
        pytest.param((60, 50), (100, 100), False, False, id="inaccurate, so the end is unknown"),
        pytest.param((60, 50), None, True, False, id="without an end"),
    ],
)
def test_progressive_passes_bring_the_ball_closer_to_the_goal(
    tmp_path: Path,
    start: tuple[int, int],
    end: tuple[int, int] | None,
    accurate: bool,
    progressive: bool,
) -> None:
    event = files.event(1, 1, 8, 85, 1801 if accurate else 1802, start=start, end=end)

    assert (Action.PROGRESSIVE_PASSES in actions_of(tmp_path, event)) == progressive


def test_the_lateral_position_is_the_median_of_touches_in_open_play(tmp_path: Path) -> None:
    (appearance,) = appearances(
        tmp_path,
        [files.match(1, 10, [files.squad_member(1)])],
        [
            files.event(1, 1, 8, 85, 1801, start=(40, 10)),
            files.event(1, 1, 8, 85, 1801, start=(40, 14)),
            files.event(1, 1, 7, 72, 1801, start=(40, 90)),
            files.event(1, 1, 8, 85, 1801, start=(0, 0)),  # position unknown
            files.event(1, 1, 3, 30, 1801, start=(100, 100)),  # corner
        ],
    )

    assert appearance.lateral_position == 14
    assert appearance.touches == 3


def test_events_belong_to_the_player_and_match_they_name(tmp_path: Path) -> None:
    matches = [
        files.match(1, 10, [files.squad_member(1), files.squad_member(2)], date="2018-01-01"),
        files.match(2, 10, [files.squad_member(1)], date="2018-01-02"),
    ]
    events = [
        files.event(1, 1, 2, 20),
        files.event(1, 0, 2, 20),  # not attributed to anyone
        files.event(2, 1, 2, 20),
        files.event(2, 1, 2, 20),
    ]

    result = appearances(tmp_path, matches, events)

    assert [(a.player.id, a.actions.get(Action.FOULS, 0)) for a in result] == [
        (1, 1),
        (2, 0),
        (1, 2),
    ]
