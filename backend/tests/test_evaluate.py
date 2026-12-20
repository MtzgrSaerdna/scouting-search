"""The command that measures the search, with a language model that only pretends."""

from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from fake_embedder import FakeEmbedder
from fake_language_model import USAGE, FakeLanguageModel
from profiles import criteria, profile

from scouting_search.application.language_model import InvalidAnswer, LanguageModelUnavailable
from scouting_search.application.search_players import DraftClaim, DraftRationale, Justification
from scouting_search.domain.player import Position
from scouting_search.domain.search_criteria import StatisticPreference, Wish
from scouting_search.domain.statistics import Level, Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport
from scouting_search.infrastructure.onnx_embedder import OnnxEmbedder
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.presentation.cli import main
from scouting_search.presentation.evaluation import Options, run_evaluation

QUERIES = """
reviewed = false

[[query]]
name = "crossing-left-back"
english = "Fast left-back who crosses a lot"
german = "Schneller Linksverteidiger, der viel flankt"

[query.criteria]
positions = ["left_back"]
style = "He crosses a lot."
wishes = [{ wish = "crosses a lot", statistics = { crosses_per_90 = "high" } }]

[query.expected]
rule = { crosses_per_90 = "high" }
players = [{ id = 1, competition = "Bundesliga", name = "F. Secretname1" }]

[[query.unsupported]]
wish = "Speed"
english = ["fast"]
german = ["schnell"]
"""

CROSSES = StatisticPreference(Statistic.CROSSES_PER_90, Level.HIGH)
UNDERSTOOD = criteria(
    positions=(Position.LEFT_BACK,),
    style="He crosses a lot.",
    wishes=(Wish("crosses a lot", (CROSSES,)),),
    not_applied=("fast",),
)


def justification(*rationales: tuple[int, str, str]) -> Justification:
    return Justification(
        tuple(
            DraftRationale(player, (DraftClaim(text, (evidence,)),))
            for player, text, evidence in rationales
        )
    )


FORWARD = profile(3, Position.FORWARD)
GOOD = justification(
    (1, "He crosses a lot.", "1.crosses_per_90"), (2, "He rarely crosses.", "2.passage_1")
)


@pytest.fixture
def repository(migrated_database_url: str) -> PostgresPlayerRepository:
    """Two left-backs, of whom one crosses a lot, and a forward."""
    repository = PostgresPlayerRepository(migrated_database_url)
    rare = replace(profile(2), statistics={Statistic.CROSSES_PER_90: StatisticValue(0.2, 5)})
    people = [(profile(1), "Often crosses."), (rare, "Defends."), (FORWARD, "Shoots.")]
    repository.replace_profiles([person for person, _ in people])
    for person, text in people:
        report = SyntheticReport(person, (Passage(text, ()),), "fake", Decimal(0))
        repository.save_report(report)
        repository.save_embedding(report, FakeEmbedder().embed_passage(text), "fake")
    return repository


class Evaluation:
    def __init__(
        self,
        repository: PostgresPlayerRepository,
        directory: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        self._repository = repository
        self._capsys = capsys
        self.directory = directory
        self.queries = directory / "queries.toml"
        self.queries.write_text(QUERIES)

    def run(
        self,
        answers: Sequence[object] = (),
        max_cost: str | None = None,
        claims_sample: Path | None = None,
        expected_results: Path | None = None,
    ) -> tuple[str, FakeLanguageModel]:
        model = FakeLanguageModel(answers, name="claude-opus-5-5")
        options = Options(
            queries=self.queries,
            answers=self.directory / "answers",
            max_cost=Decimal(max_cost) if max_cost else None,
            claims_sample=claims_sample,
            expected_results=expected_results,
        )
        run_evaluation(options, self._repository, FakeEmbedder(), model.name, lambda: model)
        return self._capsys.readouterr().out, model


@pytest.fixture
def evaluation(
    repository: PostgresPlayerRepository, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> Evaluation:
    return Evaluation(repository, tmp_path, capsys)


def row(output: str, start: str) -> list[str]:
    """The cells of the only line that starts like this, without its first cell."""
    (line,) = [line for line in output.splitlines() if line.strip().startswith(start)]
    return line.strip().removeprefix(start).split()


def test_without_a_spending_cap_it_estimates_the_cost_and_ranks_for_free(
    evaluation: Evaluation,
) -> None:
    output, model = evaluation.run()

    assert model.requests == []
    assert "4 requests" in output
    for name in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"):
        assert name in output
    # Matching, expected, recall, by chance, style only and the number of shared statistics
    assert row(output, "crossing-left-back") == ["2", "1", "100%", "100%", "100%", "1/1"]
    assert "have not been reviewed" in output
    assert "Nothing has been paid for" in output
    assert "Language gap" not in output


def test_with_a_spending_cap_it_reports_every_measure_by_language(evaluation: Evaluation) -> None:
    forward = replace(UNDERSTOOD, positions=(Position.FORWARD,), not_applied=("teuer",))
    unsupported = justification((1, "He crosses 9 times.", "1.crosses_per_90"))

    output, model = evaluation.run([UNDERSTOOD, GOOD, forward, unsupported], max_cost="1")

    assert len(model.requests) == 4
    assert output.index("$") < output.index("Criteria accuracy")  # the estimate comes first
    assert row(output, "Queries with all filters right") == ["1/1", "0/1", "-100"]
    assert row(output, "Filters right") == ["1/1", "0/1", "-100"]
    assert row(output, "Unsupported wishes reported") == ["1/1", "0/1", "-100"]
    assert row(output, "Statistics of the rule chosen") == ["1/1", "1/1", "+0"]
    assert row(output, "Recall@10") == ["100%", "0%", "-100"]
    assert row(output, "Rationales accepted") == ["2/2", "0/1", "-100"]
    assert "German crossing-left-back: positions wrong" in output
    assert "1 x unsupported_number" in output
    assert "Spent $0.04" in output


def test_a_second_run_uses_the_saved_answers_and_needs_no_cap(evaluation: Evaluation) -> None:
    first, _ = evaluation.run([UNDERSTOOD, GOOD] * 2, max_cost="1")

    second, model = evaluation.run()

    assert model.requests == []
    assert "Recall@10" in second
    assert first[first.index("Criteria accuracy") :] == second[second.index("Criteria accuracy") :]


def test_an_interrupted_run_shows_no_measures_and_continues_where_it_stopped(
    evaluation: Evaluation, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit, match=r"Down(.|\n)*same command"):
        evaluation.run([UNDERSTOOD, GOOD, LanguageModelUnavailable("Down")], max_cost="1")
    assert "Recall@10" not in capsys.readouterr().out

    output, model = evaluation.run([UNDERSTOOD, GOOD], max_cost="1")

    assert len(model.requests) == 2
    assert "2 requests" in output
    assert "Recall@10" in output


def test_an_interrupted_run_names_everything_that_may_have_been_billed(
    evaluation: Evaluation, capsys: pytest.CaptureFixture[str]
) -> None:
    timeout = LanguageModelUnavailable("Timed out", possibly_billed=True)

    with pytest.raises(SystemExit, match="Timed out"):
        evaluation.run([UNDERSTOOD, GOOD, timeout], max_cost="1")

    output = capsys.readouterr().out
    assert "Spent $0.04, including up to $0.02 for a request without an answer" in output


def test_it_stops_before_the_cap_could_be_exceeded(evaluation: Evaluation) -> None:
    with pytest.raises(SystemExit, match=r"at most \$0.025"):
        evaluation.run([UNDERSTOOD, GOOD], max_cost="0.025")

    _, model = evaluation.run([GOOD, UNDERSTOOD, GOOD], max_cost="1")
    assert len(model.requests) == 3


def test_an_unusable_interpretation_counts_as_a_failure(evaluation: Evaluation) -> None:
    unusable = InvalidAnswer("Too long", USAGE)

    output, _ = evaluation.run([unusable, UNDERSTOOD, GOOD], max_cost="1")

    assert row(output, "Queries with all filters right") == ["0/1", "1/1", "+100"]
    assert row(output, "Recall@10") == ["0%", "100%", "+100"]
    assert "English crossing-left-back: no criteria, Too long" in output


def test_unusable_rationales_count_as_not_accepted(evaluation: Evaluation) -> None:
    unusable = InvalidAnswer("Too long", USAGE)

    output, _ = evaluation.run([UNDERSTOOD, unusable, UNDERSTOOD, GOOD], max_cost="1")

    assert row(output, "Rationales accepted") == ["0/2", "2/2", "+100"]
    assert "2 x Too long" in output


def test_an_empty_shortlist_that_is_expected_counts_separately(evaluation: Evaluation) -> None:
    evaluation.queries.write_text(
        QUERIES.replace('["left_back"]', '["goalkeeper"]').replace(
            'players = [{ id = 1, competition = "Bundesliga", name = "F. Secretname1" }]',
            "players = []",
        )
    )
    goalkeeper = replace(UNDERSTOOD, positions=(Position.GOALKEEPER,))

    output, model = evaluation.run([goalkeeper, UNDERSTOOD, GOOD], max_cost="1")

    assert len(model.requests) == 3  # no rationales for an empty shortlist
    assert row(output, "Empty shortlist stayed empty") == ["1/1", "0/1", "-100"]
    assert row(output, "Recall@10") == ["-", "-", "-"]


def test_expected_players_that_do_not_follow_from_the_rule_are_refused(
    evaluation: Evaluation,
) -> None:
    evaluation.queries.write_text(QUERIES.replace("id = 1", "id = 2"))

    with pytest.raises(SystemExit, match=r"crossing-left-back(.|\n)*F. Secretname1"):
        evaluation.run([UNDERSTOOD, GOOD], max_cost="1")


def test_a_sample_of_claims_is_written_for_a_person_to_judge(
    evaluation: Evaluation, tmp_path: Path
) -> None:
    file = tmp_path / "claims.md"
    evaluation.run([UNDERSTOOD, GOOD] * 2, max_cost="1", claims_sample=file)

    sheet = file.read_text()
    assert sheet.count("Supported:") == 4
    assert "He crosses a lot." in sheet
    assert "crosses_per_90: 3.21, percentile 81" in sheet
    assert "Synthetic report" in sheet
    with pytest.raises(SystemExit, match="exists"):
        evaluation.run(claims_sample=file)


def test_the_expected_results_are_written_for_review(
    evaluation: Evaluation, tmp_path: Path
) -> None:
    file = tmp_path / "expected.md"
    evaluation.run(expected_results=file)

    document = file.read_text()
    assert "Schneller Linksverteidiger, der viel flankt" in document
    assert "| F. Secretname1 | Secretclub |" in document
    assert "3.21 (81)" in document
    assert "Speed" in document


def test_measuring_the_whole_search_needs_an_api_key(
    evaluation: Evaluation,
    migrated_database_url: str,
    embedder: OnnxEmbedder,  # makes sure that the files of the model are there
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", migrated_database_url)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "meant-for-something-else")
    files = ["--queries", str(evaluation.queries), "--answers", str(evaluation.directory)]

    with pytest.raises(SystemExit, match="CLAUDE_API_KEY"):
        main(["evaluate", "--max-cost", "1", *files])
