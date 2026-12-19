from collections import Counter

from profiles import profile

from scouting_search.domain.competition import Competition
from scouting_search.domain.player import Position
from scouting_search.domain.report_selection import select_for_reports

PROFILES = [
    profile(index, position, competition)
    for index, (position, competition) in enumerate(
        (position, competition)
        for position in Position
        for competition in Competition
        for _ in range(20)
    )
]


def test_reports_are_spread_evenly_over_positions_and_competitions() -> None:
    selected = select_for_reports(PROFILES, 200)

    cells = Counter((chosen.position, chosen.competition) for chosen in selected)
    assert len(selected) == 200
    assert len(cells) == 30
    assert set(cells.values()) == {6, 7}


def test_the_selection_does_not_depend_on_the_order_of_the_profiles() -> None:
    assert select_for_reports(PROFILES[::-1], 50) == select_for_reports(PROFILES, 50)


def test_every_left_back_under_23_gets_a_report() -> None:
    young = [profile(1000 + n, Position.LEFT_BACK, Competition.SERIE_A, age=22) for n in range(12)]
    young.append(profile(2000, Position.LEFT_BACK, Competition.SERIE_A, age=23))

    selected = select_for_reports(PROFILES + young, 60)

    assert len(selected) == 60
    assert [chosen for chosen in young if chosen in selected] == young[:12]


def test_the_first_reports_already_cover_every_position() -> None:
    selected = select_for_reports(PROFILES, 200)

    assert {chosen.position for chosen in selected[:6]} == set(Position)


def test_a_position_with_few_profiles_leaves_its_share_to_the_others() -> None:
    few = [p for p in PROFILES if p.position is not Position.GOALKEEPER] + [
        profile(5000, Position.GOALKEEPER)
    ]

    assert len(select_for_reports(few, 200)) == 200


def test_fewer_profiles_than_wanted_are_all_selected() -> None:
    assert len(select_for_reports(PROFILES[:3], 200)) == 3
