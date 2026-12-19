"""The files of the test set: its queries, what each version finds, and the judgements."""

import csv
import json
import tomllib
from collections.abc import Iterable, Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, TypeAdapter

from scouting_search.domain.evaluation import Language
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.relevance import (
    BlindQuery,
    BlindTestSet,
    FoundPlayers,
    Verdict,
    Version,
    anonymous_id,
)
from scouting_search.domain.statistics import Statistic, statistics_for


class _Query(BaseModel):
    model_config = ConfigDict(extra="forbid")  # so that a misspelled key is noticed

    name: str
    german: str
    english: str
    judged: bool = True
    note: str = ""


class _File(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixed: bool
    query: tuple[_Query, ...]


class InvalidFile(Exception):
    """A file cannot be used. The message says what to correct."""


def load_test_set(file: Path) -> BlindTestSet:
    """Raises ValueError if the file does not have the expected structure."""
    content = _File.model_validate(tomllib.loads(file.read_text(encoding="utf-8")))
    return BlindTestSet(
        content.fixed,
        tuple(
            BlindQuery(
                query.name,
                {Language.ENGLISH: query.english, Language.GERMAN: query.german},
                query.judged,
            )
            for query in content.query
        ),
    )


_FOUND = TypeAdapter(tuple[FoundPlayers, ...])


def write_version(version: Version, test_set: BlindTestSet, model: str, directory: Path) -> Path:
    """Raises FileExistsError, because each version is evaluated only once."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{version.name}.json"
    content = {
        "model": model,
        "queries": _texts(test_set),
        "found": _FOUND.dump_python(version.found, mode="json"),
    }
    with path.open("x", encoding="utf-8") as file:
        file.write(json.dumps(content, ensure_ascii=False, indent=2) + "\n")
    return path


def read_version(name: str, test_set: BlindTestSet, directory: Path) -> Version:
    """Raises InvalidFile if the version is unknown or was recorded for other queries."""
    path = directory / f"{name}.json"
    if not path.exists():
        raise InvalidFile(f"{path} does not exist. Record this version with save-shortlists")
    content = json.loads(path.read_text(encoding="utf-8"))
    if content["queries"] != _texts(test_set):
        raise InvalidFile(f"The queries have changed since {path} was written")
    return Version(name, _FOUND.validate_python(content["found"]))


def _texts(test_set: BlindTestSet) -> dict[str, dict[str, str]]:
    return {
        query.name: {str(language): text for language, text in query.texts.items()}
        for query in test_set.queries
    }


_FIXED_COLUMNS = ("id", "query", "verdict", "position", "age", "height_cm", "foot", "minutes")


def write_judgement_sheet(rows: Iterable[tuple[BlindQuery, PlayerProfile]], path: Path) -> None:
    """Shows neither who the player is nor why he was found. Raises FileExistsError rather than
    overwriting judgements."""
    rows = list(rows)
    positions = {profile.position for _, profile in rows}
    statistics = [s for s in Statistic if any(s in statistics_for(p) for p in positions)]
    # With a byte order mark, without which Excel misreads characters such as "ö".
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([*_FIXED_COLUMNS, *(_title(statistic) for statistic in statistics)])
        for query, profile in rows:
            writer.writerow(
                [
                    anonymous_id(query, profile.key),
                    query.texts[Language.GERMAN],
                    "",
                    profile.position.replace("_", " "),
                    profile.age,
                    profile.player.height_cm or "unknown",
                    profile.player.foot or "unknown",
                    profile.minutes,
                    *(_cell(profile, statistic) for statistic in statistics),
                ]
            )


def _title(statistic: Statistic) -> str:
    return statistic.replace("_", " ") + (" in %" if statistic.is_rate else "")


def _cell(profile: PlayerProfile, statistic: Statistic) -> str:
    if statistic not in statistics_for(profile.position):
        return ""
    value = profile.statistics.get(statistic)
    return f"{value.value} (P{value.percentile})" if value else "too few attempts"


def read_verdicts(path: Path, expected: Sequence[str]) -> dict[str, Verdict]:
    """By anonymous ID. Raises InvalidFile if a verdict is missing or makes no sense."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        # In some languages, spreadsheets separate the columns with semicolons.
        delimiter = ";" if ";" in file.readline() else ","
        file.seek(0)
        rows = list(csv.DictReader(file, delimiter=delimiter))
    if not rows or not {"id", "verdict"} <= set(rows[0]):
        raise InvalidFile("The file needs the columns id and verdict, and a row for each player")
    verdicts: dict[str, Verdict] = {}
    for number, row in enumerate(rows, start=2):
        try:
            verdict = Verdict(int(row["verdict"] or ""))
        except ValueError:
            raise InvalidFile(f"Row {number} needs the verdict 2, 1 or 0") from None
        if verdicts.setdefault(row["id"], verdict) is not verdict:
            raise InvalidFile(f"Row {number} contradicts an earlier row for the same player")
    if missing := set(expected) - set(verdicts):
        raise InvalidFile(f"{len(missing)} players of these versions are not in the file")
    return verdicts
