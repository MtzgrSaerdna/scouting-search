"""Comparing versions of the ranking by blind judgements."""

import csv
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from fake_embedder import FakeEmbedder
from fake_language_model import FakeLanguageModel
from profiles import criteria, profile

from scouting_search.application.language_model import LanguageModelUnavailable
from scouting_search.application.search_players import MAX_QUERY_LENGTH
from scouting_search.domain.evaluation import Language
from scouting_search.domain.player import Position
from scouting_search.domain.relevance import (
    BlindQuery,
    BlindTestSet,
    FoundPlayers,
    ProfileKey,
    Verdict,
    Version,
    anonymous_id,
    compare_versions,
    language_overlap,
    players_to_judge,
)
from scouting_search.domain.statistics import Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.infrastructure.test_set_files import load_test_set, write_version
from scouting_search.presentation.cli import main
from scouting_search.presentation.test_set import Files, save_shortlists

TEST_SET = Path(__file__).parents[2] / "evaluation" / "test-set"

QUERIES = """
fixed = true

[[query]]
name = "crosser"
german = "Linksverteidiger, der viel flankt"
english = "Left-back who crosses a lot"

[[query]]
name = "fast"
german = "Schneller Spieler"
english = "Fast player"
judged = false
"""

CROSSER = BlindQuery(
    "crosser",
    {
        Language.GERMAN: "Linksverteidiger, der viel flankt",
        Language.ENGLISH: "Left-back who crosses a lot",
    },
    judged=True,
)
FAST = BlindQuery(
    "fast", {Language.GERMAN: "Schneller Spieler", Language.ENGLISH: "Fast player"}, judged=False
)


def key(number: int) -> ProfileKey:
    return profile(number).key


def version(name: str, german: dict[str, list[int]], english: dict[str, list[int]]) -> Version:
    return Version(
        name,
        tuple(
            FoundPlayers(query, language, tuple(map(key, numbers)), ("Tempo",))
            for language, found in ((Language.GERMAN, german), (Language.ENGLISH, english))
            for query, numbers in found.items()
        ),
    )


def simple(name: str, crossers: list[int]) -> Version:
    found = {"crosser": crossers, "fast": [9]}
    return version(name, found, found)


def test_players_of_both_versions_are_judged_once_and_only_where_it_is_possible() -> None:
    test_set = BlindTestSet(True, (CROSSER, FAST))
    before, after = simple("a", [1, 2, 3]), simple("b", [3, 4])

    rows = players_to_judge(test_set, [before, after])

    assert sorted(player for _, player in rows) == [key(n) for n in (1, 2, 3, 4)]
    assert {query.name for query, _ in rows} == {"crosser"}
    assert players_to_judge(test_set, [after, before]) == rows  # the order reveals no version


def test_points_count_every_place_and_empty_places_count_nothing() -> None:
    test_set = BlindTestSet(True, (CROSSER, FAST))
    verdicts = {
        anonymous_id(CROSSER, key(1)): Verdict.FITS,
        anonymous_id(CROSSER, key(2)): Verdict.PARTLY_FITS,
        anonymous_id(CROSSER, key(3)): Verdict.DOES_NOT_FIT,
    }

    result = compare_versions(test_set, simple("a", [2, 3]), simple("b", [1, 2]), verdicts)

    assert result.before == pytest.approx(0.05)
    assert result.after == pytest.approx(0.15)
    assert (result.won, result.lost, result.tied) == (1, 0, 0)
    assert result.is_better


def test_a_higher_mean_is_not_enough_if_as_many_queries_are_lost() -> None:
    other = replace(CROSSER, name="other")
    test_set = BlindTestSet(True, (CROSSER, other))
    before = version("a", {"crosser": [1], "other": [2]}, {})
    after = version("b", {"crosser": [2], "other": [3]}, {})
    verdicts = {
        anonymous_id(CROSSER, key(1)): Verdict.DOES_NOT_FIT,
        anonymous_id(CROSSER, key(2)): Verdict.FITS,
        anonymous_id(other, key(2)): Verdict.PARTLY_FITS,
        anonymous_id(other, key(3)): Verdict.DOES_NOT_FIT,
    }

    result = compare_versions(test_set, before, after, verdicts)

    assert result.after > result.before
    assert (result.won, result.lost) == (1, 1)
    assert not result.is_better


def test_the_languages_overlap_by_what_both_find() -> None:
    found = version("a", {"crosser": [1, 2], "fast": []}, {"crosser": [2, 3], "fast": []})

    assert language_overlap(BlindTestSet(True, (CROSSER, FAST)), found) == pytest.approx(1 / 3)


def test_the_real_queries_can_be_searched() -> None:
    queries = load_test_set(TEST_SET / "queries.toml").queries

    assert len({query.name for query in queries}) == len(queries)
    assert all(0 < len(q.texts[lang]) <= MAX_QUERY_LENGTH for q in queries for lang in Language)


@pytest.fixture
def repository(
    migrated_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> PostgresPlayerRepository:
    """25 left-backs, of whom the first has no cross accuracy."""
    monkeypatch.setenv("DATABASE_URL", migrated_database_url)
    repository = PostgresPlayerRepository(migrated_database_url)
    people = [profile(number) for number in range(1, 26)]
    people[0] = replace(people[0], statistics={Statistic.CROSSES_PER_90: StatisticValue(0.2, 5)})
    repository.replace_profiles(people)
    for person in people:
        report = SyntheticReport(person, (Passage("Crosses.", ()),), "fake", Decimal(0))
        repository.save_report(report)
        repository.save_embedding(report, FakeEmbedder().embed_passage("cross"), "fake")
    return repository


@pytest.fixture
def files(tmp_path: Path) -> Files:
    (tmp_path / "queries.toml").write_text(QUERIES, encoding="utf-8")
    return Files(tmp_path)


UNDERSTOOD = criteria(positions=(Position.LEFT_BACK,), style="He crosses a lot.")


def save(
    name: str,
    files: Files,
    repository: PostgresPlayerRepository,
    *answers: object,
    max_cost: str | None = "1",
) -> FakeLanguageModel:
    model = FakeLanguageModel(answers or (UNDERSTOOD,), name="claude-opus-5-5")
    cap = Decimal(max_cost) if max_cost else None
    save_shortlists(name, files, cap, repository, FakeEmbedder(), model.name, lambda: model)
    return model


def test_without_a_highest_cost_nothing_is_asked_or_recorded(
    files: Files, repository: PostgresPlayerRepository, capsys: pytest.CaptureFixture[str]
) -> None:
    model = save("before", files, repository, max_cost=None)

    assert model.requests == []
    assert "4 requests" in capsys.readouterr().out
    assert not files.shortlists.exists()


def test_a_version_is_recorded_once_without_showing_whom_it_finds(
    files: Files, repository: PostgresPlayerRepository, capsys: pytest.CaptureFixture[str]
) -> None:
    model = save("before", files, repository)

    output = capsys.readouterr().out
    assert len(model.requests) == 4  # no rationales
    assert "Secretname" not in output
    assert "Secretname" not in (files.shortlists / "before.json").read_text()
    with pytest.raises(SystemExit, match="only once"):
        save("before", files, repository)


def test_an_unfinished_test_set_is_not_evaluated(
    files: Files, repository: PostgresPlayerRepository
) -> None:
    files.queries.write_text(QUERIES.replace("fixed = true", "fixed = false"), encoding="utf-8")

    with pytest.raises(SystemExit, match="not complete"):
        save("before", files, repository)


def test_the_first_version_needs_enough_players_to_choose_from(
    files: Files, repository: PostgresPlayerRepository
) -> None:
    narrow = replace(UNDERSTOOD, max_age=18)

    with pytest.raises(SystemExit, match="crosser: 0"):
        save("before", files, repository, narrow)

    assert not files.shortlists.exists()


def test_after_an_interruption_nothing_is_paid_for_twice(
    files: Files, repository: PostgresPlayerRepository
) -> None:
    with pytest.raises(SystemExit, match="offline"):
        save("before", files, repository, UNDERSTOOD, LanguageModelUnavailable("offline"))

    assert len(save("before", files, repository).requests) == 3


@pytest.fixture
def recorded(files: Files, repository: PostgresPlayerRepository) -> Files:
    """Two versions that share one of their players."""
    test_set = load_test_set(files.queries)
    for recorded in (simple("before", [1, 2]), simple("after", [2, 3])):
        write_version(recorded, test_set, "fake", files.shortlists)
    return files


def arguments(command: str, sheet: Path, files: Files) -> list[str]:
    return [command, str(sheet), "before", "after", "--test-set", str(files.directory)]


def judge(sheet: Path, verdicts: dict[str, str], delimiter: str = ",") -> None:
    """Saves the file like a spreadsheet would after the judgement."""
    with sheet.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        row["verdict"] = verdicts[row["id"]]
    with sheet.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)


def test_the_sheet_shows_the_statistics_but_not_who_it_is_or_why(
    recorded: Files, tmp_path: Path
) -> None:
    sheet = tmp_path / "sheet.csv"

    main(arguments("export-judgements", sheet, recorded))

    text = sheet.read_text(encoding="utf-8-sig")
    for secret in ("Secret", "Bundesliga", "Iceland", "before", "after", "rank", "score"):
        assert secret not in text
    with sheet.open(encoding="utf-8-sig", newline="") as file:
        rows = {row["id"]: row for row in csv.DictReader(file)}
    assert set(rows) == {anonymous_id(CROSSER, key(number)) for number in (1, 2, 3)}
    usual = rows[anonymous_id(CROSSER, key(2))]
    assert usual["query"] == "Linksverteidiger, der viel flankt"
    assert (usual["verdict"], usual["position"], usual["age"]) == ("", "left back", "25")
    assert usual["crosses per 90"] == "3.21 (P81)"
    assert rows[anonymous_id(CROSSER, key(1))]["cross accuracy in %"] == "too few attempts"
    assert "save rate in %" not in usual
    with pytest.raises(SystemExit, match="may contain judgements"):
        main(arguments("export-judgements", sheet, recorded))


@pytest.mark.parametrize("delimiter", [",", ";"])
def test_the_judged_sheet_decides_which_version_is_better(
    recorded: Files, tmp_path: Path, capsys: pytest.CaptureFixture[str], delimiter: str
) -> None:
    sheet = tmp_path / "sheet.csv"
    main(arguments("export-judgements", sheet, recorded))
    verdicts = {anonymous_id(CROSSER, key(n)): v for n, v in ((1, "0"), (2, "1"), (3, "2"))}
    judge(sheet, verdicts, delimiter)

    main(arguments("rate-judgements", sheet, recorded))

    output = capsys.readouterr().out
    assert "before 5.0%, after 15.0%" in output
    assert "after wins 1 queries, loses 0 and ties 0" in output
    assert "after is better" in output
    assert "after, fast, german: reported as not applied: Tempo" in output


@pytest.mark.parametrize("verdict", ["", "3", "yes"])
def test_an_incomplete_judgement_is_refused(recorded: Files, tmp_path: Path, verdict: str) -> None:
    sheet = tmp_path / "sheet.csv"
    main(arguments("export-judgements", sheet, recorded))
    judge(sheet, {anonymous_id(CROSSER, key(n)): verdict for n in (1, 2, 3)})

    with pytest.raises(SystemExit, match="Row 2 needs the verdict"):
        main(arguments("rate-judgements", sheet, recorded))


def test_queries_cannot_change_after_a_version_was_recorded(
    recorded: Files, tmp_path: Path
) -> None:
    recorded.queries.write_text(QUERIES.replace("viel flankt", "oft flankt"), encoding="utf-8")

    with pytest.raises(SystemExit, match="queries have changed"):
        main(arguments("export-judgements", tmp_path / "sheet.csv", recorded))
