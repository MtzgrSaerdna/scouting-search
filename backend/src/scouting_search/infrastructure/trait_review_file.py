"""The CSV file in which a person reviews extracted traits, one row per passage."""

import csv
import re
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

from scouting_search.domain.synthetic_report import SYNTHETIC_LABEL
from scouting_search.domain.trait import PlayerTraits, Trait
from scouting_search.domain.trait_review import ReviewedPassage

_COLUMNS = (
    "report",
    "passage",
    "text",
    "extracted",
    "reviewed",
    "wrong",
    "missing",
    "model",
    "source",
)


class InvalidReview(Exception):
    """The file cannot be evaluated. The message says what to correct."""


def write_review(sample: Iterable[PlayerTraits], path: Path) -> None:
    """Raises FileExistsError rather than overwriting a review."""
    # With a byte order mark, without which Excel misreads characters such as "ö".
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, _COLUMNS, restval="")
        writer.writeheader()
        for traits in sample:
            profile = traits.report.profile
            for number, passage in enumerate(traits.report.passages, start=1):
                found = [found.trait for found in traits.traits if found.passage == number]
                writer.writerow(
                    {
                        "report": f"{profile.player.id} {profile.competition}",
                        "passage": number,
                        "text": passage.text,
                        "extracted": " ".join(found),
                        "model": traits.model,
                        "source": SYNTHETIC_LABEL,
                    }
                )


def read_review(path: Path) -> list[ReviewedPassage]:
    """Raises InvalidReview if a passage has not been reviewed or an entry makes no sense."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        # In some languages, spreadsheets separate the columns with semicolons.
        delimiter = ";" if ";" in file.readline() else ","
        file.seek(0)
        rows = list(csv.DictReader(file, delimiter=delimiter))
    if not rows or not set(_COLUMNS) <= set(rows[0]):
        raise InvalidReview(f"The file needs the columns {', '.join(_COLUMNS)} and a passage")

    extracted: dict[str, set[Trait]] = defaultdict(set)
    for number, row in enumerate(rows, start=2):
        extracted[row["report"]] |= _traits(row, "extracted", number)

    passages = []
    for number, row in enumerate(rows, start=2):
        if not (row["reviewed"] or "").strip():
            raise InvalidReview(f"Row {number} has not been reviewed")
        passage = ReviewedPassage(
            report=row["report"],
            extracted=_traits(row, "extracted", number),
            wrong=_traits(row, "wrong", number),
            missing=_traits(row, "missing", number),
        )
        if unknown := passage.wrong - passage.extracted:
            raise InvalidReview(f"Row {number}: {', '.join(unknown)} was not extracted there")
        passages.append(passage)

    wrong: dict[str, set[Trait]] = defaultdict(set)
    for passage in passages:
        wrong[passage.report] |= passage.wrong
    for number, passage in enumerate(passages, start=2):
        # Linked to the wrong passage, a trait is wrong there and missing here.
        correct = extracted[passage.report] - wrong[passage.report]
        if known := passage.missing & correct:
            raise InvalidReview(
                f"Row {number}: {', '.join(known)} has already been extracted from this report"
            )
    return passages


def _traits(row: dict[str, str], column: str, number: int) -> frozenset[Trait]:
    names = re.split(r"[\s,;]+", (row[column] or "").strip())
    try:
        return frozenset(Trait(name) for name in names if name)
    except ValueError as error:
        raise InvalidReview(f"Row {number}, column {column}: {error}") from error
