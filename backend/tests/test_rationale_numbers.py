"""Which numbers a rationale may state, in English and in German."""

from dataclasses import replace
from decimal import Decimal

import pytest
from fake_language_model import FakeLanguageModel
from profiles import criteria, profile

from scouting_search.application.search_players import (
    DraftClaim,
    DraftRationale,
    Justification,
    RationaleProblem,
    justify,
)
from scouting_search.domain.search_criteria import StatisticPreference, Wish
from scouting_search.domain.shortlist import MatchingPlayer
from scouting_search.domain.statistics import Level, Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport

ACCURACY = Statistic.PASS_ACCURACY
CROSSES = Statistic.CROSSES_PER_90
PLAYER = MatchingPlayer(
    SyntheticReport(
        replace(
            profile(),
            statistics={ACCURACY: StatisticValue(71.3, 12), CROSSES: StatisticValue(3.21, 81)},
        ),
        (Passage("He wins 55.5% of his duels (64th percentile) over 2,349 minutes.", ()),),
        "fake",
        Decimal(0),
    ),
    None,
)
WANTED = criteria(
    wishes=tuple(
        Wish(statistic, (StatisticPreference(statistic, Level.HIGH),))
        for statistic in (ACCURACY, CROSSES)
    )
)


def problem(text: str, *evidence: str) -> RationaleProblem | None:
    claim = DraftClaim(text, tuple(f"1.{key}" for key in evidence))
    model = FakeLanguageModel([Justification((DraftRationale(1, (claim,)),))])
    (player,) = justify("query", WANTED, [PLAYER], model)
    assert (player.rationale is None) == (player.problem is not None)
    return player.problem


@pytest.mark.parametrize(
    "text",
    [
        "90% of his passes arrive.",
        "12% of his passes arrive.",
        "He completes 71.3 passes per 90 minutes.",
        "He is in the 71st percentile.",
        "He is in the 90th percentile.",
        "He plays all 90 minutes.",
        "He completes 90 passes.",
        "He completes 71.3 passes per 90% of his matches.",
        "Ninety percent of his passes arrive.",
        "He completes ninety-one percent of his passes.",
        "He passes twice as accurately as others.",
        "90 % seiner Pässe kommen an.",
        "12 Prozent seiner Pässe kommen an.",
        "Er überspielt 12 % der Gegenspieler.",
        "12 % der anderen Pässe kommen an.",
        "Er spielt 71,3 Pässe pro 90 Minuten.",
        "Er liegt im 90. Perzentil.",
        "Er liegt im Perzentil 71,3.",
        "Er liegt um 12 Prozentpunkte darunter.",
        "Neunzig Prozent seiner Pässe kommen an.",
        "Einundneunzig Prozent seiner Pässe kommen an.",
        "Er liegt im zwölften Perzentil.",
        "Die Hälfte seiner Pässe kommt an.",
        "Ein Drittel seiner Pässe kommt an.",
        "Er passt doppelt so genau wie andere.",
        "Jeder dritte Pass kommt an.",
        "Er passt halb so genau wie andere.",
    ],
)
def test_a_number_that_the_evidence_does_not_contain_in_this_unit_is_rejected(text: str) -> None:
    assert problem(text, "pass_accuracy") in (
        RationaleProblem.UNSUPPORTED_NUMBER,
        RationaleProblem.NUMBER_AS_WORD,
    )


@pytest.mark.parametrize(
    "text",
    [
        "71.3% of his passes arrive, which is low (12th percentile).",
        "He completes 71.3 percent of his passes, at percentile 12.",
        "His pass accuracy of 71.3% is higher than that of only 12% of the other left-backs.",
        "Nur 71,3 % seiner Pässe kommen an.",
        "Nur 71,3\N{NO-BREAK SPACE}% seiner Pässe kommen an.",
        "Nur 71,3 Prozent seiner Pässe kommen an (12. Perzentil).",
        "Mit einer 71,3-prozentigen Passquote liegt er im 12. Perzentil.",
        "Seine Passquote liegt im Perzentil 12.",
        "Seine Passquote (Perzentil: 12) ist niedrig.",
        "Seine Passquote liegt in einem niedrigen Perzentil (12).",
        "Seine Passquote ist nur höher als bei 12 % der anderen Linksverteidiger.",
        "Seine Passquote ist nur höher als die von 12 % seiner Konkurrenten.",
        "Nur 12 Prozent der Spieler auf seiner Position passen ungenauer.",
    ],
)
def test_the_rate_and_the_percentile_may_be_repeated(text: str) -> None:
    assert problem(text, "pass_accuracy") is None


@pytest.mark.parametrize(
    "text",
    [
        "He delivers 3.21 crosses per 90 minutes, in the 81st percentile.",
        "He delivers 3.21 crosses per 90.",
        "Er schlägt 3,21 Flanken pro 90 Minuten.",
        "Er schlägt 3,21 Flanken je 90 Minuten und liegt damit im 81. Perzentil.",
        "Er flankt 3,21-mal in 90 Minuten.",
        "Auf 90 Minuten gerechnet sind es 3,21 Flanken.",
        "Er flankt pro neunzig Minuten öfter als 81 % der anderen.",
    ],
)
def test_the_count_per_90_minutes_may_be_repeated(text: str) -> None:
    assert problem(text, "crosses_per_90") is None


def test_numbers_of_several_statistics_may_share_their_unit() -> None:
    text = "Er liegt im 12. und 81. Perzentil"

    assert problem(text, "pass_accuracy", "crosses_per_90") is None
    assert problem(text, "pass_accuracy") is not None


def test_numbers_of_a_passage_may_be_repeated_in_the_same_unit() -> None:
    assert problem("Er gewinnt 55,5 % seiner Duelle (64. Perzentil).", "passage_1") is None
    assert problem("Er stand 2.349 Minuten auf dem Platz.", "passage_1") is None
    assert problem("Er gewinnt 64 % seiner Duelle.", "passage_1") is not None
    assert problem("Er gewinnt 55,5 Duelle.", "passage_1") is not None


@pytest.mark.parametrize(
    "text",
    [
        "Er ist einer der Spieler, die im Zweikampf selten verlieren.",
        "Er verliert den Ball oft in der eigenen Hälfte.",
        "Er spielt viele Pässe ins letzte Drittel.",
        "Im 1-gegen-1 setzt er sich selten durch.",
        "Auch im Eins-gegen-eins und in der Viererkette überzeugt er, was nicht jeder Elf gelingt.",
        "Beim Spielaufbau gibt er selten Acht.",
        "He is one of the less accurate passers into the final third.",
    ],
)
def test_words_that_only_resemble_numbers_are_accepted(text: str) -> None:
    assert problem(text, "pass_accuracy") is None
