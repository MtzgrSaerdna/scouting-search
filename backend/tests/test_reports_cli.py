import pytest
from fake_language_model import FakeLanguageModel
from profiles import profile

from scouting_search.application.generate_reports import Draft
from scouting_search.application.language_model import LanguageModelUnavailable
from scouting_search.domain.statistics import Statistic
from scouting_search.domain.synthetic_report import SYNTHETIC_LABEL, Passage
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.presentation.cli import main

TEXT = "3.21 crosses per 90. " + " ".join(["word"] * 80)
GOOD = Draft((Passage(TEXT, (Statistic.CROSSES_PER_90,)),))


@pytest.fixture
def repository(
    migrated_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> PostgresPlayerRepository:
    monkeypatch.setenv("DATABASE_URL", migrated_database_url)
    repository = PostgresPlayerRepository(migrated_database_url)
    repository.replace_profiles([profile(1), profile(2), profile(3)])
    return repository


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch) -> FakeLanguageModel:
    fake = FakeLanguageModel([GOOD])
    monkeypatch.setattr("scouting_search.presentation.cli._language_model", lambda _: fake)
    return fake


def test_without_a_highest_cost_only_an_estimate_is_shown(
    repository: PostgresPlayerRepository,
    model: FakeLanguageModel,
    capsys: pytest.CaptureFixture[str],
) -> None:
    main(["generate-reports"])

    output = capsys.readouterr().out
    assert "3 reports are missing" in output
    for name in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"):
        assert name in output
    assert "Nothing has been generated or paid for" in output
    assert model.requests == []


def test_a_trial_run_generates_and_shows_a_few_labelled_reports(
    repository: PostgresPlayerRepository,
    model: FakeLanguageModel,
    capsys: pytest.CaptureFixture[str],
) -> None:
    main(["generate-reports", "--limit", "2", "--max-cost", "1"])

    output = capsys.readouterr().out
    assert len(repository.current_reports()) == 2
    assert output.count(f"{SYNTHETIC_LABEL}\n\n{TEXT}") == 2
    assert "Spent $0.02" in output


def test_a_run_that_cannot_finish_says_how_to_continue(
    repository: PostgresPlayerRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeLanguageModel([GOOD, LanguageModelUnavailable("Claude cannot be reached")])
    monkeypatch.setattr("scouting_search.presentation.cli._language_model", lambda _: fake)

    with pytest.raises(SystemExit, match=r"Claude cannot be reached(.|\n)*same command"):
        main(["generate-reports", "--max-cost", "1"])

    assert len(repository.current_reports()) == 1


def test_a_request_that_may_have_been_billed_counts_as_spent(
    repository: PostgresPlayerRepository,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    timeout = LanguageModelUnavailable("Timed out", possibly_billed=True)
    fake = FakeLanguageModel([GOOD, timeout])
    monkeypatch.setattr("scouting_search.presentation.cli._language_model", lambda _: fake)

    with pytest.raises(SystemExit, match="Timed out"):
        main(["generate-reports", "--max-cost", "1"])

    # The answer cost $0.01, and the other request can have cost $0.02.
    output = capsys.readouterr().out
    assert "Spent $0.03, including up to $0.02 for a request without an answer" in output


def test_generating_needs_an_api_key(
    repository: PostgresPlayerRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "meant-for-something-else")

    with pytest.raises(SystemExit, match="CLAUDE_API_KEY"):
        main(["generate-reports", "--max-cost", "1"])
