"""Compares versions of the ranking by what a person thinks of the players they find."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import IntEnum
from hashlib import sha256

from scouting_search.domain.competition import Competition
from scouting_search.domain.evaluation import Language
from scouting_search.domain.shortlist import SHORTLIST_LENGTH

type ProfileKey = tuple[int, Competition, str]
"""See PlayerProfile.key."""


class Verdict(IntEnum):
    """How well a player fits a scouting query. The values are half points."""

    DOES_NOT_FIT = 0
    PARTLY_FITS = 1
    FITS = 2


@dataclass(frozen=True)
class BlindQuery:
    """A scouting query of the test set."""

    name: str
    texts: Mapping[Language, str]
    judged: bool
    """False if nobody can tell from the data who fits."""


@dataclass(frozen=True)
class BlindTestSet:
    fixed: bool
    """Whether the set is complete, so that no query may change any more."""
    queries: tuple[BlindQuery, ...]


@dataclass(frozen=True)
class FoundPlayers:
    """What one version of the search finds for a query in one language."""

    query: str
    """Its name."""
    language: Language
    players: tuple[ProfileKey, ...]
    """Best first."""
    not_applied: tuple[str, ...]


@dataclass(frozen=True)
class Version:
    """Everything that one version of the search finds for the test set."""

    name: str
    found: tuple[FoundPlayers, ...]

    def players(self, query: BlindQuery, language: Language) -> tuple[ProfileKey, ...]:
        (found,) = [f for f in self.found if (f.query, f.language) == (query.name, language)]
        return found.players


JUDGED_LANGUAGE = Language.GERMAN
"""The language in which the queries were written. Judging both would take twice as long."""


def anonymous_id(query: BlindQuery, player: ProfileKey) -> str:
    """Tells the rows for a person to judge apart, without telling who the player is."""
    return sha256("/".join(map(str, (query.name, *player))).encode()).hexdigest()[:12]


def players_to_judge(
    test_set: BlindTestSet, versions: Sequence[Version]
) -> list[tuple[BlindQuery, ProfileKey]]:
    """Everyone on the shortlist of any version, once for each query. The order within a query says
    nothing about the version or the rank."""
    return [
        (query, player)
        for query in test_set.queries
        if query.judged
        for player in sorted(
            {player for version in versions for player in version.players(query, JUDGED_LANGUAGE)},
            key=lambda player: anonymous_id(query, player),
        )
    ]


@dataclass(frozen=True)
class Comparison:
    """Two versions of the search, compared by the same judgements."""

    before: float
    """From 0 to 1: the mean over the places of the shortlist and the queries. A player who fits
    counts 1, one who partly fits ½. An empty place counts 0."""
    after: float
    won: int
    """Queries for which the later version is better."""
    lost: int
    tied: int

    @property
    def is_better(self) -> bool:
        """The condition for adopting the later version, set before any result was known."""
        return self.after > self.before and self.won > self.lost


def compare_versions(
    test_set: BlindTestSet, before: Version, after: Version, verdicts: Mapping[str, Verdict]
) -> Comparison:
    """The verdicts belong to anonymous IDs. Raises KeyError if one is missing."""
    queries = [query for query in test_set.queries if query.judged]

    def half_points(version: Version) -> list[int]:
        return [
            sum(verdicts[anonymous_id(query, p)] for p in version.players(query, JUDGED_LANGUAGE))
            for query in queries
        ]

    old, new = half_points(before), half_points(after)
    highest = Verdict.FITS * SHORTLIST_LENGTH * len(queries)
    return Comparison(
        before=sum(old) / highest,
        after=sum(new) / highest,
        won=sum(b > a for a, b in zip(old, new, strict=True)),
        lost=sum(b < a for a, b in zip(old, new, strict=True)),
        tied=sum(b == a for a, b in zip(old, new, strict=True)),
    )


def language_overlap(test_set: BlindTestSet, version: Version) -> float | None:
    """The share of the players found in either language that are found in both, as a mean over the
    queries. Queries without any player are left out."""
    shares = []
    for query in test_set.queries:
        english, german = (set(version.players(query, language)) for language in Language)
        if english | german:
            shares.append(len(english & german) / len(english | german))
    return sum(shares) / len(shares) if shares else None
