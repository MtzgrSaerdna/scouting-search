from decimal import Decimal

import pytest
from profiles import profile

from scouting_search.domain.statistics import Statistic
from scouting_search.domain.synthetic_report import Passage, SyntheticReport
from scouting_search.domain.trait import (
    VOCABULARY,
    FoundTrait,
    Kind,
    Trait,
    find_trait_problems,
)

# Crosses: 34.5% accurate, 72nd percentile. Passes: 52nd. Fouls: 8th.
REPORT = SyntheticReport(
    profile(),
    (
        Passage("34.5% of his crosses arrive.", (Statistic.CROSS_ACCURACY,)),
        Passage(
            "0.84 fouls per 90, and 90.0% of passes are accurate.",
            (Statistic.FOULS_PER_90, Statistic.PASS_ACCURACY),
        ),
    ),
    "fake",
    Decimal(0),
)


def problems(*found: tuple[Trait, int]) -> list[str]:
    return find_trait_problems([FoundTrait(trait, passage) for trait, passage in found], REPORT)


def test_traits_that_the_passages_and_statistics_support_are_accepted() -> None:
    assert problems((Trait.ACCURATE_CROSSING, 1), (Trait.FEW_FOULS, 2)) == []
    assert problems() == []


@pytest.mark.parametrize(
    ("found", "reason"),
    [
        ((Trait.ACCURATE_CROSSING, 3), "passage 3, which does not exist"),
        ((Trait.ACCURATE_CROSSING, 0), "passage 0, which does not exist"),
        ((Trait.ACCURATE_CROSSING, 2), "passage 2 does not cite cross_accuracy"),
        ((Trait.INACCURATE_CROSSING, 1), "cross_accuracy is not low"),
        ((Trait.ACCURATE_PASSING, 2), "pass_accuracy is not high"),
        ((Trait.MANY_FOULS, 2), "fouls_per_90 is not high"),
    ],
)
def test_an_unsupported_trait_is_a_problem(found: tuple[Trait, int], reason: str) -> None:
    (problem,) = problems(found)

    assert reason in problem


def test_a_trait_is_linked_to_one_passage_only() -> None:
    (problem,) = problems((Trait.FEW_FOULS, 2), (Trait.FEW_FOULS, 2))

    assert "more than once" in problem


def test_low_is_good_for_fouls_and_dangerous_losses() -> None:
    strengths = {trait for trait, meaning in VOCABULARY.items() if meaning.kind is Kind.STRENGTH}

    assert {Trait.FEW_FOULS, Trait.FEW_DANGEROUS_LOSSES} <= strengths
    assert not {Trait.MANY_FOULS, Trait.MANY_DANGEROUS_LOSSES} & strengths


def test_mere_activity_is_neither_a_strength_nor_a_weakness() -> None:
    """Many defensive actions can also mean that the team defends a lot."""
    used = {meaning.statistic for meaning in VOCABULARY.values()}

    assert not used & {
        Statistic.DEFENSIVE_DUELS_PER_90,
        Statistic.INTERCEPTIONS_PER_90,
        Statistic.CLEARANCES_PER_90,
        Statistic.SAVES_PER_90,
        Statistic.GOALS_CONCEDED_PER_90,
        Statistic.CROSSES_PER_90,
    }


def test_every_trait_of_the_vocabulary_has_a_meaning() -> None:
    assert set(VOCABULARY) == set(Trait)
