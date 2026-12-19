from datetime import date
from pathlib import Path

import pytest
import wyscout_files as files

from scouting_search.domain.player import Foot, Player, Position
from scouting_search.domain.statistics import Action, Statistic, StatisticValue
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.presentation.cli import main


@pytest.fixture
def dataset(tmp_path: Path) -> Path:
    """Ten matches of a left-back, who crosses 30 times, and of two players who share 90 minutes."""
    matches, events = [], []
    for match_id in range(1, 11):
        matches.append(
            files.match(
                match_id,
                10,
                lineup=[files.squad_member(1), files.squad_member(3)],
                bench=[files.squad_member(2)],
                substitutions=[files.substitution(60, player_in=2, player_out=3)],
            )
        )
        events += [files.event(match_id, 1, 8, 85, 1801, start=(40, 8))] * 17
        events += [files.event(match_id, 1, 8, 80, 1802, start=(80, 5))] * 3
    return files.write_dataset(
        tmp_path,
        [files.player(1), files.player(2), files.player(3)],
        [files.team(10, "Köln")],
        {"Spain": matches},
        {"Spain": events},
    )


def test_importing_twice_leaves_one_profile_per_eligible_player(
    dataset: Path, migrated_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", migrated_database_url)

    main(["import-wyscout", str(dataset)])
    main(["import-wyscout", str(dataset)])

    (profile,) = PostgresPlayerRepository(migrated_database_url).profiles()
    assert profile.player == Player(
        1, "F. Last1", "First Last1", date(1995, 7, 1), "Germany", Foot.LEFT, 180
    )
    assert (profile.competition, profile.season.name) == ("La Liga", "2017/18")
    assert (profile.age, profile.minutes, profile.matches) == (22, 900, 10)
    assert (profile.position, profile.position_share) == (Position.LEFT_BACK, 1)
    assert profile.totals[Action.PASSES] == 200
    assert profile.statistics[Statistic.CROSSES_PER_90] == StatisticValue(3.0, 0)
    assert profile.statistics[Statistic.PASS_ACCURACY] == StatisticValue(85.0, 0)


def test_a_dataset_without_profiles_does_not_empty_the_database(
    dataset: Path, migrated_database_url: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATABASE_URL", migrated_database_url)
    main(["import-wyscout", str(dataset)])
    nothing = tmp_path / "nothing"
    nothing.mkdir()
    files.write_dataset(nothing, [], [], {}, {})

    with pytest.raises(ValueError, match="no player"):
        main(["import-wyscout", str(nothing)])

    assert len(PostgresPlayerRepository(migrated_database_url).profiles()) == 1
