from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal

import pytest
from fake_language_model import USAGE, FakeLanguageModel
from profiles import profile

from scouting_search.application.generate_reports import (
    Draft,
    generate_reports,
    missing_reports,
)
from scouting_search.application.language_model import (
    BudgetSpent,
    InvalidAnswer,
    LanguageModelUnavailable,
)
from scouting_search.application.paid_run import CappedLanguageModel
from scouting_search.domain.player import Position
from scouting_search.domain.statistics import Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository

PROFILES = [profile(1), profile(2), profile(3, Position.FORWARD)]
PADDING = " ".join(["word"] * 80)
GOOD = Draft((Passage(f"3.21 crosses per 90. {PADDING}", (Statistic.CROSSES_PER_90,)),))
WRONG = Draft((Passage(f"9.99 crosses per 90. {PADDING}", (Statistic.CROSSES_PER_90,)),))
UNLIMITED = Decimal(1000)


@pytest.fixture
def repository(migrated_database_url: str) -> PostgresPlayerRepository:
    repository = PostgresPlayerRepository(migrated_database_url)
    repository.replace_profiles(PROFILES)
    return repository


def run(
    repository: PostgresPlayerRepository, answers: Sequence[object], max_cost: Decimal = UNLIMITED
) -> FakeLanguageModel:
    model = FakeLanguageModel(answers)
    capped = CappedLanguageModel(model, max_cost)
    for _ in generate_reports(missing_reports(repository), capped, repository):
        pass
    return model


def test_every_selected_profile_gets_a_report(repository: PostgresPlayerRepository) -> None:
    run(repository, [GOOD])

    reports = repository.current_reports()
    assert [report.profile for report in reports] == PROFILES
    assert {report.passages for report in reports} == {GOOD.passages}
    assert {(report.model, report.cost_usd) for report in reports} == {("fake", USAGE.cost_usd)}


def test_the_model_learns_the_statistics_but_not_who_the_player_is(
    repository: PostgresPlayerRepository,
) -> None:
    request = run(repository, [GOOD]).requests[0]

    assert "crosses_per_90: 3.21 (81st percentile, high)" in request.content
    assert "cross_accuracy: 34.5% (72nd percentile, high)" in request.content
    assert "fouls_per_90: 0.84 (8th percentile, very low)" in request.content
    for private in ("Secretname", "Secretclub", "Iceland", "Bundesliga", "1993"):
        assert private not in request.instructions + request.content


def test_an_interrupted_run_continues_without_paying_for_finished_reports_again(
    repository: PostgresPlayerRepository,
) -> None:
    with pytest.raises(LanguageModelUnavailable):
        run(repository, [GOOD, LanguageModelUnavailable("offline")])
    assert len(repository.current_reports()) == 1

    assert len(run(repository, [GOOD]).requests) == 2
    assert len(run(repository, [GOOD]).requests) == 0
    assert len(repository.current_reports()) == 3


def test_a_wrong_number_is_sent_back_and_the_rejected_draft_is_counted(
    repository: PostgresPlayerRepository,
) -> None:
    model = run(repository, [WRONG, GOOD])

    assert "9.99" in model.requests[1].content
    reports = repository.current_reports()
    assert {report.passages for report in reports} == {GOOD.passages}
    assert sum(report.cost_usd for report in reports) == 4 * USAGE.cost_usd


def test_an_incomplete_answer_is_asked_for_again(repository: PostgresPlayerRepository) -> None:
    run(repository, [InvalidAnswer("cut off", USAGE), GOOD])

    reports = repository.current_reports()
    assert sum(report.cost_usd for report in reports) == 4 * USAGE.cost_usd


def test_a_report_that_stays_wrong_is_not_saved(repository: PostgresPlayerRepository) -> None:
    model = FakeLanguageModel([WRONG])

    outcomes = [
        outcome for _, outcome in generate_reports(missing_reports(repository), model, repository)
    ]

    assert repository.current_reports() == []
    assert len(model.requests) == 9
    assert [outcome.value for outcome in outcomes] == [None] * 3
    assert "9.99" in outcomes[0].problems[0]
    assert outcomes[0].cost_usd == 3 * USAGE.cost_usd


def test_generation_stops_before_it_could_exceed_the_highest_cost(
    repository: PostgresPlayerRepository,
) -> None:
    # A request costs 0.01, but could cost 0.02.
    with pytest.raises(BudgetSpent):
        run(repository, [GOOD], max_cost=Decimal("0.03"))

    assert len(repository.current_reports()) == 2


def test_a_changed_profile_makes_its_report_outdated(repository: PostgresPlayerRepository) -> None:
    run(repository, [GOOD])
    changed = replace(
        PROFILES[0],
        statistics={**PROFILES[0].statistics, Statistic.CROSSES_PER_90: StatisticValue(3.5, 85)},
    )

    repository.replace_profiles([changed, *PROFILES[1:]])

    assert [report.profile for report in repository.current_reports()] == PROFILES[1:]
    assert missing_reports(repository) == [changed]

    new = Draft((Passage(f"3.5 crosses per 90. {PADDING}", (Statistic.CROSSES_PER_90,)),))
    run(repository, [new])
    assert repository.current_reports()[0].passages == new.passages


def test_importing_unchanged_profiles_again_keeps_the_reports(
    repository: PostgresPlayerRepository,
) -> None:
    run(repository, [GOOD])

    repository.replace_profiles(PROFILES)

    assert missing_reports(repository) == []
