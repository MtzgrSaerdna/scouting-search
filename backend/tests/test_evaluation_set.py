from pathlib import Path

import pytest

from scouting_search.application.search_players import MAX_QUERY_LENGTH
from scouting_search.domain.competition import Competition
from scouting_search.domain.evaluation import ExpectedPlayer, Language
from scouting_search.domain.player import Position
from scouting_search.domain.search_criteria import StatisticPreference
from scouting_search.domain.shortlist import SHORTLIST_LENGTH
from scouting_search.domain.statistics import Level, Statistic, statistics_for
from scouting_search.infrastructure.evaluation_set import load_evaluation_set

QUERIES = Path(__file__).parents[2] / "evaluation" / "queries.toml"


def test_the_example_of_the_specification_is_part_of_the_set() -> None:
    evaluation = load_evaluation_set(QUERIES)

    example = evaluation.queries[0]
    assert example.texts[Language.ENGLISH] == (
        "Left-back under 23 who crosses a lot and is comfortable in build-up play."
    )
    assert example.criteria.positions == (Position.LEFT_BACK,)
    assert example.criteria.max_age == 22
    assert example.criteria.min_age is None
    assert example.rule == (
        StatisticPreference(Statistic.CROSSES_PER_90, Level.HIGH),
        StatisticPreference(Statistic.PASS_ACCURACY, Level.HIGH),
    )
    assert example.expected == (ExpectedPlayer(344132, Competition.LA_LIGA, "T. Hernández"),)
    assert example.shared_statistics == (Statistic.CROSSES_PER_90, Statistic.PASS_ACCURACY)


def test_every_query_can_be_searched_and_fully_answered() -> None:
    queries = load_evaluation_set(QUERIES).queries

    assert len({query.name for query in queries}) == len(queries) == 11
    for query in queries:
        assert all(0 < len(query.texts[language]) <= MAX_QUERY_LENGTH for language in Language)
        assert len(query.expected) <= SHORTLIST_LENGTH
        assert query.rule
        assert all(
            preference.statistic in statistics_for(position)
            for position in query.criteria.positions
            for preference in (*query.rule, *query.criteria.statistics)
        )


def test_a_misspelled_key_is_refused(tmp_path: Path) -> None:
    file = tmp_path / "queries.toml"
    file.write_text(QUERIES.read_text().replace("max_age", "maximum_age", 1))

    with pytest.raises(ValueError, match="maximum_age"):
        load_evaluation_set(file)


def test_the_document_for_review_shows_the_current_set() -> None:
    """Its statistics come from the database, so only the rest can be compared here."""
    evaluation = load_evaluation_set(QUERIES)
    document = QUERIES.with_name("expected-results.md").read_text()

    assert ("State: reviewed" in document) is evaluation.reviewed
    for query in evaluation.queries:
        assert all(text in document for text in query.texts.values())
        section = document.split(f". {query.name}\n")[1].split("\n## ")[0]
        listed = [
            line.split(" | ")[0].removeprefix("| ")
            for line in section.splitlines()
            if line.startswith("| ") and not line.startswith(("| Player", "| ---"))
        ]
        assert listed == [player.name for player in query.expected]
