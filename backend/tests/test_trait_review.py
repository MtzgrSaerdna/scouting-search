import csv
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from profiles import profile

from scouting_search.domain.player import Position
from scouting_search.domain.statistics import Statistic
from scouting_search.domain.synthetic_report import SYNTHETIC_LABEL, Passage, SyntheticReport
from scouting_search.domain.trait import FoundTrait, PlayerTraits, Trait
from scouting_search.domain.trait_review import measure_quality, select_for_review
from scouting_search.infrastructure.trait_review_file import (
    InvalidReview,
    read_review,
    write_review,
)

PASSAGES = (
    Passage("Seine Flanken für Köln: 34.5%; gut.", (Statistic.CROSS_ACCURACY,)),
    Passage("He rarely fouls, 0.84 per 90.", (Statistic.FOULS_PER_90,)),
)


def traits(number: int, position: Position = Position.LEFT_BACK) -> PlayerTraits:
    return PlayerTraits(
        SyntheticReport(profile(number, position), PASSAGES, "fake", Decimal(0)),
        (FoundTrait(Trait.ACCURATE_CROSSING, 1), FoundTrait(Trait.FEW_FOULS, 2)),
        "fake",
        Decimal(0),
    )


def fill_in(path: Path, *answers: dict[str, str], delimiter: str = ",") -> None:
    """Saves the file like a spreadsheet would after a review."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    for row, answer in zip(rows, answers, strict=True):
        row.update(answer)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)


def test_the_sample_is_spread_over_positions_and_always_the_same() -> None:
    everyone = [
        traits(number, position)
        for number in range(1, 11)
        for position in (Position.LEFT_BACK, Position.FORWARD)
    ]

    sample = select_for_review(everyone, 6)

    positions = [chosen.report.profile.position for chosen in sample]
    assert positions.count(Position.FORWARD) == positions.count(Position.LEFT_BACK) == 3
    assert select_for_review(reversed(everyone), 6) == sample
    assert len(select_for_review(everyone, 100)) == 20


def test_the_file_shows_each_labelled_passage_with_its_traits(tmp_path: Path) -> None:
    path = tmp_path / "review.csv"

    write_review([traits(1)], path)

    with path.open(encoding="utf-8-sig", newline="") as file:
        first, second = csv.DictReader(file)
    assert first["text"] == PASSAGES[0].text
    assert first["extracted"] == "accurate_crossing"
    assert second["extracted"] == "few_fouls"
    assert first["source"] == SYNTHETIC_LABEL
    assert (first["reviewed"], first["wrong"], first["missing"]) == ("", "", "")


def test_a_review_is_never_overwritten(tmp_path: Path) -> None:
    path = tmp_path / "review.csv"
    path.write_text("hours of work")

    with pytest.raises(FileExistsError):
        write_review([traits(1)], path)

    assert path.read_text() == "hours of work"


@pytest.mark.parametrize("delimiter", [",", ";"])
def test_quality_follows_from_the_reviewed_file(tmp_path: Path, delimiter: str) -> None:
    path = tmp_path / "review.csv"
    write_review([traits(1), traits(2)], path)
    fill_in(
        path,
        {"reviewed": "x"},
        {"reviewed": "x", "wrong": "few_fouls", "missing": "goalscoring, assisting"},
        {"reviewed": "x"},
        {"reviewed": "x"},
        delimiter=delimiter,
    )

    quality = measure_quality(read_review(path))

    # 4 were extracted and 3 of them are right. 2 more should have been found.
    assert (quality.reports, quality.passages) == (2, 4)
    assert (quality.correct, quality.wrong.total(), quality.missing.total()) == (3, 1, 2)
    assert quality.precision == 0.75
    assert quality.recall == 0.6
    assert quality.wrong == {Trait.FEW_FOULS: 1}


def test_without_any_traits_there_is_no_precision_or_recall(tmp_path: Path) -> None:
    path = tmp_path / "review.csv"
    write_review([replace(traits(1), traits=())], path)
    fill_in(path, {"reviewed": "x"}, {"reviewed": "x"})

    quality = measure_quality(read_review(path))

    assert (quality.precision, quality.recall) == (None, None)


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ({}, "Row 3 has not been reviewed"),
        ({"reviewed": "x", "wrong": "few_fowls"}, "Row 3.*few_fowls"),
        ({"reviewed": "x", "wrong": "many_fouls"}, "Row 3.*many_fouls.*not extracted"),
        ({"reviewed": "x", "missing": "few_fouls"}, "Row 3.*few_fouls.*already"),
    ],
)
def test_an_incomplete_or_contradictory_review_is_refused(
    tmp_path: Path, answer: dict[str, str], reason: str
) -> None:
    path = tmp_path / "review.csv"
    write_review([traits(1)], path)
    fill_in(path, {"reviewed": "x"}, answer)

    with pytest.raises(InvalidReview, match=reason):
        read_review(path)


def test_a_file_that_is_no_review_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "review.csv"
    path.write_text("a,b\n1,2\n")

    with pytest.raises(InvalidReview, match="columns"):
        read_review(path)
