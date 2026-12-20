from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from profiles import profile

from scouting_search.domain.competition import Competition
from scouting_search.domain.statistics import Statistic
from scouting_search.domain.synthetic_report import Passage, SyntheticReport
from scouting_search.domain.trait import FoundTrait, PlayerTraits, Trait
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.presentation.app import create_app
from scouting_search.presentation.settings import Settings

PASSAGES = (
    Passage("His crosses are accurate: 34.5%.", (Statistic.CROSS_ACCURACY,)),
    Passage("He rarely fouls, 0.84 per 90.", (Statistic.FOULS_PER_90,)),
)


def summary(number: int, competition: str = "La Liga") -> dict[str, object]:
    return {
        "player_id": number,
        "name": f"F. Secretname{number}",
        "clubs": ["Secretclub"],
        "position": "left_back",
        "competition": competition,
    }


@pytest.fixture
def client(migrated_database_url: str) -> TestClient:
    repository = PostgresPlayerRepository(migrated_database_url)
    found = {
        1: (FoundTrait(Trait.ACCURATE_CROSSING, 1), FoundTrait(Trait.FEW_FOULS, 2)),
        2: (FoundTrait(Trait.FEW_FOULS, 2),),
    }
    profiles = [profile(number, competition=Competition.LA_LIGA) for number in (1, 2, 3)]
    repository.replace_profiles(profiles)
    for one in profiles:
        report = SyntheticReport(one, PASSAGES, "fake", Decimal(0))
        repository.save_report(report)
        if one.player.id in found:
            repository.save_traits(PlayerTraits(report, found[one.player.id], "fake", Decimal(0)))
    return TestClient(create_app(Settings(database_url=migrated_database_url)))


def test_lists_the_players_whose_traits_are_known(client: TestClient) -> None:
    assert client.get("/api/traits").json() == [summary(1), summary(2)]


def test_shows_each_trait_with_its_labelled_passage_and_who_shares_it(client: TestClient) -> None:
    response = client.get("/api/traits/1/La%20Liga")

    assert response.status_code == 200
    assert response.json() == {
        "player": summary(1),
        "source": "synthetic_report",
        "traits": [
            {
                "name": "accurate_crossing",
                "kind": "strength",
                "passage": "His crosses are accurate: 34.5%.",
                "shared_by": [],
            },
            {
                "name": "few_fouls",
                "kind": "strength",
                "passage": "He rarely fouls, 0.84 per 90.",
                "shared_by": [summary(2)],
            },
        ],
    }


@pytest.mark.parametrize("path", ["3/La Liga", "1/Bundesliga", "99/La Liga"])
def test_a_player_without_known_traits_is_not_found(client: TestClient, path: str) -> None:
    response = client.get(f"/api/traits/{path}")

    assert response.status_code == 404
    assert response.json()["detail"] == {"code": "no_traits_known"}


def test_says_that_traits_are_unavailable_without_a_database() -> None:
    nothing_listens_here = "postgresql://scouting:secret@127.0.0.1:1/scouting"
    client = TestClient(create_app(Settings(database_url=nothing_listens_here)))

    for path in ("/api/traits", "/api/traits/1/La Liga"):
        response = client.get(path)
        assert response.status_code == 503
        assert response.json()["detail"] == {"code": "database_unavailable"}
