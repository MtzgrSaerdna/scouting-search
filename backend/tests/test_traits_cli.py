import csv
from decimal import Decimal
from pathlib import Path

import pytest
from fake_language_model import USAGE, FakeLanguageModel
from profiles import profile

from scouting_search.application.extract_traits import Extraction
from scouting_search.application.language_model import InvalidAnswer, LanguageModelUnavailable
from scouting_search.domain.statistics import Statistic
from scouting_search.domain.synthetic_report import SYNTHETIC_LABEL, Passage, SyntheticReport
from scouting_search.domain.trait import FoundTrait, Trait
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.presentation.cli import main

PASSAGES = (Passage("He rarely fouls, 0.84 per 90.", (Statistic.FOULS_PER_90,)),)
GOOD = Extraction((FoundTrait(Trait.FEW_FOULS, 1),))


@pytest.fixture
def repository(
    migrated_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> PostgresPlayerRepository:
    monkeypatch.setenv("DATABASE_URL", migrated_database_url)
    repository = PostgresPlayerRepository(migrated_database_url)
    profiles = [profile(1), profile(2), profile(3)]
    repository.replace_profiles(profiles)
    for one in profiles:
        repository.save_report(SyntheticReport(one, PASSAGES, "fake", Decimal(0)))
    return repository


def use(monkeypatch: pytest.MonkeyPatch, *answers: object) -> FakeLanguageModel:
    fake = FakeLanguageModel(answers)
    monkeypatch.setattr("scouting_search.presentation.cli._language_model", lambda _: fake)
    return fake


def test_without_a_highest_cost_only_an_estimate_is_shown(
    repository: PostgresPlayerRepository,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = use(monkeypatch, GOOD)

    main(["extract-traits"])

    output = capsys.readouterr().out
    assert "3 reports have not been searched" in output
    assert "claude-opus-5-5" in output
    assert "Nothing has been extracted or paid for" in output
    assert model.requests == []


def test_a_trial_run_shows_the_labelled_reports_with_their_traits(
    repository: PostgresPlayerRepository,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    use(monkeypatch, GOOD)

    main(["extract-traits", "--limit", "2", "--max-cost", "1"])

    output = capsys.readouterr().out
    assert len(repository.current_traits()) == 2
    assert output.count(f"{SYNTHETIC_LABEL}\n\n{PASSAGES[0].text}") == 2
    assert output.count("Traits: few_fouls (passage 1)") == 2
    assert "Spent $0.02" in output


def test_a_run_that_cannot_finish_names_everything_that_was_billed(
    repository: PostgresPlayerRepository,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    use(monkeypatch, GOOD, InvalidAnswer("cut off", USAGE), LanguageModelUnavailable("offline"))

    with pytest.raises(SystemExit, match=r"offline(.|\n)*same command"):
        main(["extract-traits", "--max-cost", "1"])

    assert "Saved the traits of 1 reports, rejected 0. Spent $0.02" in capsys.readouterr().out


def test_a_request_that_may_have_been_billed_counts_as_spent(
    repository: PostgresPlayerRepository,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    timeout = LanguageModelUnavailable("Timed out", possibly_billed=True)
    use(monkeypatch, GOOD, timeout)

    with pytest.raises(SystemExit, match="Timed out"):
        main(["extract-traits", "--max-cost", "1"])

    # The answer cost $0.01, and the other request can have cost $0.02.
    output = capsys.readouterr().out
    assert "Spent $0.03, including up to $0.02 for a request without an answer" in output


def test_extracting_needs_an_api_key(
    repository: PostgresPlayerRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "meant-for-something-else")

    with pytest.raises(SystemExit, match="CLAUDE_API_KEY"):
        main(["extract-traits", "--max-cost", "1"])


def test_a_reviewed_sample_tells_the_quality(
    repository: PostgresPlayerRepository,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    use(monkeypatch, GOOD)
    main(["extract-traits", "--max-cost", "1"])
    path = tmp_path / "review.csv"

    main(["export-trait-sample", str(path), "--reports", "2"])

    assert "few_fouls" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="exists already"):
        main(["export-trait-sample", str(path)])
    with pytest.raises(SystemExit, match="Row 2 has not been reviewed"):
        main(["rate-traits", str(path)])

    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    rows[0] |= {"reviewed": "x", "wrong": "few_fouls"}
    rows[1] |= {"reviewed": "x"}
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    main(["rate-traits", str(path)])

    output = capsys.readouterr().out
    assert "Reviewed 2 passages of 2 reports" in output
    assert "Precision: 50%" in output
    assert "Recall: 100%" in output
    assert "Wrong: few_fouls (1)" in output


def test_a_sample_needs_extracted_traits(
    repository: PostgresPlayerRepository, tmp_path: Path
) -> None:
    with pytest.raises(SystemExit, match="extract-traits first"):
        main(["export-trait-sample", str(tmp_path / "review.csv")])
