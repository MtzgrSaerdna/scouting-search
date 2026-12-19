"""Finds the numbers in an English or German text, and what each of them counts.

It knows the usual ways to write about statistics and does not understand the text: it cannot tell
which statistic a number is about.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum, auto

from scouting_search.domain.statistics import Statistic, StatisticValue


class Unit(Enum):
    COUNT = auto()
    """Also used if the text names no unit that is known here."""
    RATE = auto()
    """In percent."""
    PERCENTILE = auto()
    MINUTES = auto()
    MATCHES = auto()


@dataclass(frozen=True)
class StatedNumber:
    text: str
    unit: Unit
    values: frozenset[Decimal]
    """More than one if the text is ambiguous: "2.349" is above two thousand in German. None if it
    is not a number in any language that is expected."""

    def states(self, statistic: Statistic, value: StatisticValue) -> bool:
        """Whether this is the value or the percentile of the statistic, in the right unit."""
        if self.unit is Unit.PERCENTILE:
            return Decimal(value.percentile) in self.values
        unit = Unit.RATE if statistic.is_rate else Unit.COUNT
        return self.unit is unit and Decimal(str(value.value)) in self.values

    def repeats(self, other: "StatedNumber") -> bool:
        return self.unit is other.unit and not self.values.isdisjoint(other.values)


# What contains a number without stating one: the unit of the counts, and one-on-one duels.
_IGNORED = re.compile(
    r"\b(?:(?:per|every|pro|je)[\s-](?:90|neunzig)(?:[\s-](?:minutes|Minuten)\b)?"
    r"|(?:in|over|alle|auf|über)\s(?:90|neunzig)[\s-](?:minutes|Minuten)\b"
    r"|1[\s-]?(?:gegen|on|vs?)[\s-]?1)\b(?![.,]\d|\s?%|\s(?:percent|per cent|Prozent)\b)",
    re.IGNORECASE,
)

_PLAYERS = (
    r"(?:others|players|peers|(?:(?:left|right|centre|full)[\s-]?)?backs|goalkeepers|defenders"
    r"|midfielders|forwards"
    r"|(?:anderen|übrigen)(?!\s(?-i:[A-ZÄÖÜ]))"  # not "der anderen Pässe"
    r"|(?!Gegen)\w*(?:spielern?|verteidigern?)|Stürmern?|Angreifern?|Torhütern?|Keepern?"
    r"|Konkurrenten|\w*kollegen)\b"
)
# A percentile in other words: "more than 81% of the other left-backs"
_OF_PLAYERS = (
    rf"(?=\s(?:(?:of|the|all|other|von|der|den|aller|allen|seiner|anderen|übrigen)\s)*{_PLAYERS}"
    r"|\s(?:in|auf) (?:his|the|this|dieser|seiner|der) position\b)"
)
_PERCENT = r"(?:\s?%|[\s-](?:percent|per cent|Prozent|prozentig\w*)\b)"
_NUMBER = re.compile(
    r"(?P<text>(?P<before>\b(?:percentile(?: rank)?|Perzentil\w*)(?:\s(?:of|is|von|bei|ist))?"
    r"(?::?\s|\s\((?=\d+\))))?"
    r"(?P<digits>\d+(?:[.,]\d+)*)"
    rf"(?:(?P<percentile>(?:st|nd|rd|th)\b|(?:\.|er)?[\s-]?Perzentil\w*|{_PERCENT}{_OF_PLAYERS})"
    rf"|(?P<rate>{_PERCENT})"
    r"|(?P<minutes>\s(?:minutes|Minuten)\b)"
    r"|(?P<matches>\s(?:matches|games|appearances|Spielen?|Partien|Einsätzen?)\b))?)"
    r"(?:\spercentile\b)?",
    re.IGNORECASE,
)
_SHARES_UNIT = re.compile(r"\.?\s(?:and|or|to|und|oder|bis)\s", re.IGNORECASE)
"""Between two numbers of which only the second has a unit, as in "12. und 81. Perzentil"."""


def stated_numbers(text: str, *, or_german: bool = False) -> list[StatedNumber]:
    """Leaves out the 90 in "per 90 minutes". Numbers are read as written in English and, if
    wanted, also as in German, with a decimal comma."""
    text = _IGNORED.sub("", text)
    numbers: list[StatedNumber] = []
    following: re.Match[str] | None = None
    for match in reversed(list(_NUMBER.finditer(text))):
        unit = _unit(match)
        if (
            unit is Unit.COUNT
            and following
            and _SHARES_UNIT.fullmatch(text, match.end(), following.start())
        ):
            unit = numbers[-1].unit
        numbers.append(
            StatedNumber(match["text"], unit, frozenset(_values(match["digits"], or_german)))
        )
        following = match
    return numbers[::-1]


def _unit(match: re.Match[str]) -> Unit:
    if match["before"] or match["percentile"]:
        return Unit.PERCENTILE
    if match["rate"]:
        return Unit.RATE
    if match["minutes"]:
        return Unit.MINUTES
    return Unit.MATCHES if match["matches"] else Unit.COUNT


def _values(digits: str, or_german: bool) -> Iterable[Decimal]:
    if re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", digits):
        yield Decimal(digits.replace(",", ""))
    if or_german and re.fullmatch(r"(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d+)?", digits):
        yield Decimal(digits.replace(".", "").replace(",", "."))


_DIGIT = r"(?:ein|zwei|zwo|drei|vier|fünf|sechs|sieben|acht|neun)"
_TEN = r"(?:zwan|drei|vier|fünf|sech|sieb|acht|neun)(?:zig|ßig|ssig)"
_NUMBER_WORD = re.compile(
    r"\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    r"|(?:thir|four|fif|six|seven|eigh|nine)teen"
    r"|(?:twen|thir|for|fif|six|seven|eigh|nine)ty"
    r"|dozen|hundred|thousand|twice|thrice|double|triple|quarter|half (?:of|his|as)"
    r"|(?:one|a)[- ]third|one (?:percent|per cent)|every (?:second|third|fourth|fifth)"
    # German. Left out because they usually mean something else: "ein", "eins gegen eins",
    # "letztes Drittel", "eigene Hälfte", "Acht geben" and "die Elf".
    r"|zwei|drei|vier|fünf|sechs|sieben|(?-i:acht|elf)|neun|zehn|zwölf"
    r"|(?:drei|vier|fünf|sech|sieb|acht|neun)zehn"
    rf"|(?:{_DIGIT}und)?{_TEN}|{_DIGIT}?(?:hundert|tausend)(?:prozentig\w*)?"
    rf"|(?:{_DIGIT}|zehn)(?:mal|fach\w*)|(?:{_DIGIT}und)?{_TEN}(?:ste[nrs]?|prozentig\w*)"
    r"|(?:\w*zehn|elf|zwölf)te[nrs]?"
    r"|(?:erste|zweite|dritte|vierte|fünfte|sechste|siebte|achte|neunte)[nr]? Perzentil"
    r"|halb so|doppelt\w*|dutzend\w*|ein Prozent|(?:ein|drei)\s?viertel|ein Drittel"
    r"|die Hälfte (?:der|seiner|aller|von)|jede[nrs]? (?:zweite|dritte|vierte|fünfte)[nrs]?)\b",
    re.IGNORECASE,
)


def number_words(text: str) -> list[str]:
    """Numbers that are written as words, so that they cannot be compared with statistics."""
    return [match[0] for match in _NUMBER_WORD.finditer(_IGNORED.sub("", text))]
