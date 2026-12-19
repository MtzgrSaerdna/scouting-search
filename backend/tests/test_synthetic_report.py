from dataclasses import replace
from decimal import Decimal

import pytest
from profiles import profile

from scouting_search.domain.statistics import Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport, find_problems

# Its statistics: 3.21 crosses per 90 (81st percentile), 34.5% accurate (72nd), 90% of passes
# accurate (52nd), 0.84 fouls per 90 (8th). He played 2349 minutes in 29 matches.
PROFILE = profile()
PADDING = " ".join(["word"] * 80)
CROSSES = Statistic.CROSSES_PER_90
CROSS_ACCURACY = Statistic.CROSS_ACCURACY
PASS_ACCURACY = Statistic.PASS_ACCURACY


def problems(text: str, *statistics: Statistic) -> list[str]:
    return find_problems([Passage(f"{text} {PADDING}", statistics)], PROFILE)


@pytest.mark.parametrize(
    "text",
    [
        "He delivers 3.21 crosses per 90 minutes.",
        "He delivers 3.21 crosses per 90.",
        "His volume of crosses is in the 81st percentile.",
        "With 3.21 crosses (81st percentile) over 2,349 minutes and 29 matches, he is a threat.",
    ],
)
def test_statements_that_match_the_cited_statistic_are_accepted(text: str) -> None:
    assert problems(text, CROSSES) == []


def test_rates_are_stated_in_percent() -> None:
    assert problems("He completes 90% of his passes.", PASS_ACCURACY) == []
    assert problems("He completes 90.0 percent of his passes.", PASS_ACCURACY) == []


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("He delivers 3.21 crosses per 90, 4.5 of them dangerous.", "4.5"),
        ("He delivers 3.2 crosses per 90 (81st percentile).", "3.2"),
        ("He delivers 3.21 crosses per 90 (82nd percentile).", "82nd"),
        ("He delivers 3.21 crosses and completes 81% of them.", "81%"),
        ("He delivers 3.21 crosses and completes 34.5% of them.", "34.5%"),  # not cited
        ("He delivers 3.21 crosses over 2,350 minutes.", "2,350 minutes"),
        ("He delivers 3.21 crosses in 28 matches.", "28 matches"),
        ("He delivers 3.21 crosses in 2017.", "2017"),
    ],
)
def test_a_number_that_the_cited_statistics_do_not_contain_is_a_problem(
    text: str, number: str
) -> None:
    (problem,) = problems(text, CROSSES)

    assert f'"{number}"' in problem


def test_numbers_must_be_written_as_digits_so_that_they_can_be_checked() -> None:
    (problem,) = problems("He delivers 3.21 crosses, twice as many as others.", CROSSES)

    assert '"twice"' in problem


def test_a_characteristic_is_not_a_claim_about_character() -> None:
    assert problems("Delivering 3.21 crosses per 90 characterises him.", CROSSES) == []


def test_every_cited_statistic_must_be_stated() -> None:
    (problem,) = problems("He delivers 3.21 crosses per 90.", CROSSES, CROSS_ACCURACY)

    assert "cross_accuracy" in problem


def test_a_statistic_that_the_profile_lacks_cannot_be_cited() -> None:
    (problem,) = problems("He is often in the air.", Statistic.AERIAL_DUEL_WIN_RATE)

    assert "aerial_duel_win_rate" in problem


def test_a_passage_without_evidence_is_a_problem() -> None:
    (problem,) = problems("He is a fine full-back.")

    assert "cites no statistic" in problem


@pytest.mark.parametrize(
    "claim",
    ["injuries", "leadership", "mentality", "pace", "his family", "potential", "composure"],
)
def test_claims_that_no_statistic_supports_are_a_problem(claim: str) -> None:
    (problem,) = problems(f"He delivers 3.21 crosses and is known for {claim}.", CROSSES)

    assert claim.split()[-1] in problem


@pytest.mark.parametrize(
    "guess", ["reads the game well", "avoids risk", "has many because his team attacks"]
)
def test_guessed_reasons_and_intentions_are_a_problem(guess: str) -> None:
    assert len(problems(f"He delivers 3.21 crosses and {guess}.", CROSSES)) == 1


LOSSES = Statistic.DANGEROUS_LOSSES_PER_90


@pytest.mark.parametrize(
    ("claim", "percentile", "inverted"),
    [
        ("He rarely loses the ball, with 0.31 dangerous losses per 90.", 98, True),
        ("He has few dangerous losses, 0.31 per 90.", 50, True),
        ("He rarely loses the ball, with 0.31 dangerous losses per 90.", 12, False),
        ("He often loses the ball, with 0.31 dangerous losses per 90.", 98, False),
        ("He rarely shoots. He has 0.31 dangerous losses per 90.", 98, False),
    ],
)
def test_a_high_value_of_something_undesirable_must_not_be_praised_as_rare(
    claim: str, percentile: int, inverted: bool
) -> None:
    careless = replace(PROFILE, statistics={LOSSES: StatisticValue(0.31, percentile)})

    found = find_problems([Passage(f"{claim} {PADDING}", (LOSSES,))], careless)

    assert bool(found) == inverted


def test_reports_that_are_too_short_or_too_long_are_a_problem() -> None:
    short = Passage("He delivers 3.21 crosses per 90.", (CROSSES,))
    long = replace(short, text=f"{short.text} {PADDING * 5}")

    assert "words" in find_problems([short], PROFILE)[0]
    assert "words" in find_problems([long], PROFILE)[0]


def test_the_complete_text_of_a_report_says_that_it_is_synthetic() -> None:
    report = SyntheticReport(
        PROFILE, (Passage("First.", ()), Passage("Second.", ())), "m", Decimal(0)
    )

    assert report.text.startswith("Synthetic report")
    assert report.text.endswith("First.\n\nSecond.")
