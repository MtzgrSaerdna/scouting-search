from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal

import pytest
from fake_language_model import USAGE, FakeLanguageModel
from profiles import profile

from scouting_search.application.extract_traits import Extraction, extract_traits
from scouting_search.application.language_model import (
    BudgetSpent,
    InvalidAnswer,
    LanguageModelUnavailable,
)
from scouting_search.application.paid_run import CappedLanguageModel
from scouting_search.domain.competition import Competition
from scouting_search.domain.player import Position
from scouting_search.domain.statistics import Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport
from scouting_search.domain.trait import FoundTrait, Trait
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository

PROFILES = [profile(1), profile(2), profile(3, Position.FORWARD)]
PASSAGES = (
    Passage("His crosses are accurate: 34.5%.", (Statistic.CROSS_ACCURACY,)),
    Passage("He rarely fouls, 0.84 per 90.", (Statistic.FOULS_PER_90,)),
)
CROSSING = FoundTrait(Trait.ACCURATE_CROSSING, 1)
FEW_FOULS = FoundTrait(Trait.FEW_FOULS, 2)
GOOD = Extraction((CROSSING, FEW_FOULS))
WRONG = Extraction((FoundTrait(Trait.ACCURATE_CROSSING, 2),))


def report(number: int) -> SyntheticReport:
    return SyntheticReport(PROFILES[number - 1], PASSAGES, "fake", Decimal(0))


@pytest.fixture
def repository(migrated_database_url: str) -> PostgresPlayerRepository:
    repository = PostgresPlayerRepository(migrated_database_url)
    repository.replace_profiles(PROFILES)
    for number in (1, 2, 3):
        repository.save_report(report(number))
    return repository


def run(
    repository: PostgresPlayerRepository, answers: Sequence[object], max_cost: str = "1000"
) -> FakeLanguageModel:
    model = FakeLanguageModel(answers)
    capped = CappedLanguageModel(model, Decimal(max_cost))
    for _ in extract_traits(repository.reports_without_traits(), capped, repository):
        pass
    return model


def test_every_trait_is_linked_to_its_player_and_the_passage_that_supports_it(
    repository: PostgresPlayerRepository,
) -> None:
    run(repository, [GOOD])

    found = repository.current_traits()
    assert [traits.report for traits in found] == [report(1), report(2), report(3)]
    assert {traits.traits for traits in found} == {(CROSSING, FEW_FOULS)}
    assert [found[0].evidence(trait) for trait in found[0].traits] == list(PASSAGES)
    assert {(traits.model, traits.cost_usd) for traits in found} == {("fake", USAGE.cost_usd)}


def test_the_model_learns_the_report_but_not_who_the_player_is(
    repository: PostgresPlayerRepository,
) -> None:
    request = run(repository, [GOOD]).requests[0]

    assert "His crosses are accurate: 34.5%." in request.content
    assert "- few_fouls (strength): fouls_per_90 is low" in request.instructions
    for private in ("Secretname", "Secretclub", "Iceland", "Bundesliga", "1993"):
        assert private not in request.instructions + request.content


def test_an_interrupted_run_continues_without_paying_for_finished_reports_again(
    repository: PostgresPlayerRepository,
) -> None:
    with pytest.raises(LanguageModelUnavailable):
        run(repository, [GOOD, LanguageModelUnavailable("offline")])
    assert len(repository.current_traits()) == 1

    assert len(run(repository, [GOOD]).requests) == 2
    assert len(run(repository, [GOOD]).requests) == 0


def test_a_report_without_any_trait_is_not_paid_for_again(
    repository: PostgresPlayerRepository,
) -> None:
    run(repository, [Extraction(())])

    assert repository.reports_without_traits() == []
    assert [traits.traits for traits in repository.current_traits()] == [()] * 3


def test_an_unsupported_trait_is_sent_back_and_rejected_answers_are_counted(
    repository: PostgresPlayerRepository,
) -> None:
    model = run(repository, [WRONG, InvalidAnswer("cut off", USAGE), GOOD])

    assert "does not cite cross_accuracy" in model.requests[1].content
    assert "cut off" in model.requests[2].content
    costs = [traits.cost_usd for traits in repository.current_traits()]
    assert costs == [3 * USAGE.cost_usd, USAGE.cost_usd, USAGE.cost_usd]


def test_traits_that_stay_unsupported_are_not_saved(repository: PostgresPlayerRepository) -> None:
    run(repository, [WRONG])

    assert repository.current_traits() == []
    assert len(repository.reports_without_traits()) == 3


def test_extraction_stops_before_it_could_exceed_the_highest_cost(
    repository: PostgresPlayerRepository,
) -> None:
    # A request costs 0.01, but could cost 0.02.
    with pytest.raises(BudgetSpent):
        run(repository, [GOOD], max_cost="0.03")

    assert len(repository.current_traits()) == 2


def test_a_replaced_report_loses_its_traits(repository: PostgresPlayerRepository) -> None:
    run(repository, [GOOD])
    new = replace(report(1), passages=(PASSAGES[1],))

    repository.save_report(new)

    assert [traits.report for traits in repository.current_traits()] == [report(2), report(3)]
    assert repository.reports_without_traits() == [new]
    assert repository.players_sharing_traits(PROFILES[1]) == {
        Trait.ACCURATE_CROSSING: [PROFILES[2]],
        Trait.FEW_FOULS: [PROFILES[2]],
    }

    run(repository, [Extraction((FoundTrait(Trait.FEW_FOULS, 1),))])
    assert repository.current_traits()[0].traits == (FoundTrait(Trait.FEW_FOULS, 1),)


def test_an_outdated_report_hides_its_traits(repository: PostgresPlayerRepository) -> None:
    run(repository, [GOOD])
    changed = replace(
        PROFILES[0],
        statistics={**PROFILES[0].statistics, Statistic.CROSS_ACCURACY: StatisticValue(20.0, 12)},
    )

    repository.replace_profiles([changed, *PROFILES[1:]])

    assert [traits.report for traits in repository.current_traits()] == [report(2), report(3)]
    assert repository.reports_without_traits() == []

    # The same words about other statistics can support other traits.
    repository.save_report(replace(report(1), profile=changed))
    assert [r.profile for r in repository.reports_without_traits()] == [changed]


def test_importing_unchanged_profiles_again_keeps_the_traits(
    repository: PostgresPlayerRepository,
) -> None:
    run(repository, [GOOD])

    repository.replace_profiles(PROFILES)

    assert len(repository.current_traits()) == 3


def test_players_who_share_a_trait_are_found_within_the_position_first(
    migrated_database_url: str,
) -> None:
    repository = PostgresPlayerRepository(migrated_database_url)
    profiles = [
        profile(1),
        profile(1, competition=Competition.SERIE_A),
        profile(2, Position.FORWARD),
        profile(3),
        profile(4),
    ]
    repository.replace_profiles(profiles)
    for one in profiles:
        repository.save_report(SyntheticReport(one, PASSAGES, "fake", Decimal(0)))
    # In the order of player and competition
    run(repository, [GOOD, GOOD, GOOD, GOOD, Extraction((FEW_FOULS,))])

    shared = repository.players_sharing_traits(profiles[0])

    assert shared == {
        Trait.ACCURATE_CROSSING: [profiles[3], profiles[2]],
        Trait.FEW_FOULS: [profiles[3], profiles[4], profiles[2]],
    }
