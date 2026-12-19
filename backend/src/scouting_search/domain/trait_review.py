"""Measures how well traits are extracted, by comparing them with what a person finds."""

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from scouting_search.domain.player import Position
from scouting_search.domain.report_selection import shuffled
from scouting_search.domain.trait import PlayerTraits, Trait

DEFAULT_SAMPLE = 20
"""Reports, which is about 80 passages."""


@dataclass(frozen=True)
class ReviewedPassage:
    report: str
    """Tells the reports apart."""
    extracted: frozenset[Trait]
    wrong: frozenset[Trait]
    """Extracted, but this passage does not express it."""
    missing: frozenset[Trait]
    """Expressed by this passage, but not extracted from the report."""


@dataclass(frozen=True)
class Quality:
    reports: int
    passages: int
    correct: int
    wrong: Counter[Trait]
    missing: Counter[Trait]

    @property
    def precision(self) -> float | None:
        """The share of the extracted traits that are right. None if nothing was extracted."""
        return _share(self.correct, self.wrong.total())

    @property
    def recall(self) -> float | None:
        """The share of the expressed traits that were extracted. None if there are none."""
        return _share(self.correct, self.missing.total())


def select_for_review(everything: Iterable[PlayerTraits], wanted: int) -> list[PlayerTraits]:
    """An arbitrary sample that is spread over the positions and always the same."""
    groups: dict[Position, list[PlayerTraits]] = defaultdict(list)
    for traits in sorted(everything, key=lambda traits: shuffled(traits.report.profile)):
        groups[traits.report.profile.position].append(traits)
    ranked = [
        (rank, position, traits)
        for position, group in groups.items()
        for rank, traits in enumerate(group)
    ]
    ranked.sort(key=lambda entry: entry[:2])
    return [traits for _, _, traits in ranked[:wanted]]


def measure_quality(passages: Sequence[ReviewedPassage]) -> Quality:
    return Quality(
        reports=len({passage.report for passage in passages}),
        passages=len(passages),
        correct=sum(len(passage.extracted - passage.wrong) for passage in passages),
        wrong=Counter(trait for passage in passages for trait in passage.wrong),
        missing=Counter(trait for passage in passages for trait in passage.missing),
    )


def _share(part: int, others: int) -> float | None:
    return part / (part + others) if part + others else None
