"""Generated reports, and the rules of ADR 0002 that can be checked automatically."""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.statistics import Statistic, StatisticValue

SYNTHETIC_LABEL = "Synthetic report, generated from match statistics. Not written by a scout."
"""Must accompany a report, or a part of it, wherever it is shown."""

MIN_WORDS = 80
MAX_WORDS = 280
"""The embedding model reads at most 512 tokens."""


@dataclass(frozen=True)
class Passage:
    """A part of a report that can serve as evidence."""

    text: str
    statistics: tuple[Statistic, ...]
    """What the passage is based on. The text states a number of each of them."""


@dataclass(frozen=True)
class SyntheticReport:
    profile: PlayerProfile
    """Exactly as it was when the report was generated."""
    passages: tuple[Passage, ...]
    model: str
    """The language model that wrote the report."""
    cost_usd: Decimal
    """What generating it cost, including rejected drafts."""

    @property
    def text(self) -> str:
        """The complete report with its label."""
        return f"{SYNTHETIC_LABEL}\n\n{self.content}"

    @property
    def content(self) -> str:
        """The report without its label, for processing only. Show the text instead."""
        return "\n\n".join(passage.text for passage in self.passages)


def find_problems(passages: Sequence[Passage], profile: PlayerProfile) -> list[str]:
    """Why these passages must not become a report about the profile. Empty if they may.

    Every number has to match a statistic that the passage cites, in the right unit. Whether the
    words around a number interpret it correctly cannot be checked here.
    """
    words = sum(len(passage.text.split()) for passage in passages)
    problems = []
    if not MIN_WORDS <= words <= MAX_WORDS:
        problems.append(f"The report has {words} words instead of {MIN_WORDS} to {MAX_WORDS}")
    for number, passage in enumerate(passages, start=1):
        problems += [f"Passage {number} {p}" for p in _passage_problems(passage, profile)]
    return problems


_PER_90 = re.compile(r"\b(?:per|every) 90(?: minutes)?\b", re.IGNORECASE)
_NUMBER = re.compile(
    r"(?P<digits>\d+(?:[.,]\d+)*)"
    r"(?:(?P<percentile>st|nd|rd|th)\b|(?P<rate> ?%| percent\b| per cent\b)"
    r"|(?P<minutes> minutes\b)|(?P<matches> (?:matches|games|appearances)\b))?",
    re.IGNORECASE,
)
_NUMBER_WORD = re.compile(
    r"\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|hundred|thousand"
    r"|twice|thrice|double|triple|quarter|half of|(?:one|a)[- ]third)\b",
    re.IGNORECASE,
)
_UNSUPPORTED = re.compile(
    # Private life, health and career
    r"\b(?:injur\w*|fitness|illness|famil\w*|private\w*|nationalit\w*|religio\w*|salar\w*|wages?"
    r"|transfer\w*|market value|contract\w*|potential\w*|prospects?|talent\w*|promising"
    r"|young\w*|veteran\w*|experienced?"
    # Character and state of mind
    r"|character|personalit\w*|mentalit\w*|attitude\w*|temperament|leader\w*|disciplin\w*"
    r"|compos\w*|confiden\w*|calm\w*|brav\w*|courage\w*|determin\w*|motivat\w*|intelligen\w*"
    r"|professional\w*|lazy|aggressi\w*|work[- ]rate|hard[- ]working"
    # Physical and tactical qualities that the statistics do not measure
    r"|pace|pacey|speed\w*|quick\w*|fast\w*|stamina|strong physical\w*"
    r"|vision|reads? the game|reading of the game"
    r"|weaker foot|left[- ]foot\w*|right[- ]foot\w*|set[- ]pieces?|corners?"
    # Guessed reasons and intentions
    r"|because|understandabl\w*|avoids?|prefers?|chooses?)\b",
    re.IGNORECASE,
)


_LOW_IS_GOOD = (
    Statistic.DANGEROUS_LOSSES_PER_90,
    Statistic.FOULS_PER_90,
    Statistic.GOALS_CONCEDED_PER_90,
)
_RARE = re.compile(
    r"\b(?:rare|rarely|few|seldom|only|just|little|careful\w*|secure\w*|safe\w*|low)\b",
    re.IGNORECASE,
)


def _inverted_claims(
    text: str, cited: Mapping[Statistic, StatisticValue]
) -> Iterable[tuple[Statistic, str]]:
    """Sentences that call a value low although most others have a lower one. Language models
    tend to turn a high percentile of something undesirable into praise."""
    for statistic in _LOW_IS_GOOD:
        value = cited.get(statistic)
        if value is None or value.percentile < 50:
            continue
        stated = re.compile(rf"(?<![\d.]){re.escape(str(value.value))}(?![\d]|\.\d)")
        for sentence in re.split(r"(?<=[.;!])\s", text):
            if stated.search(sentence) and (rare := _RARE.search(sentence)):
                yield statistic, rare[0]


def _passage_problems(passage: Passage, profile: PlayerProfile) -> Iterable[str]:
    if not passage.statistics:
        yield "cites no statistic"
    missing = [statistic for statistic in passage.statistics if statistic not in profile.statistics]
    for statistic in missing:
        yield f"cites {statistic}, which is not available for this player"

    cited = {s: profile.statistics[s] for s in passage.statistics if s not in missing}
    stated: set[Statistic] = set()
    text = _PER_90.sub("", passage.text)
    for match in _NUMBER.finditer(text):
        number = Decimal(match["digits"].replace(",", ""))
        if match["minutes"] or match["matches"]:
            supported = number == (profile.minutes if match["minutes"] else profile.matches)
        else:
            matching = {
                statistic
                for statistic, value in cited.items()
                if number
                == (value.percentile if match["percentile"] else Decimal(str(value.value)))
                and (match["percentile"] or statistic.is_rate == bool(match["rate"]))
            }
            supported = bool(matching)
            stated |= matching
        if not supported:
            yield f'states "{match[0]}", which no statistic that it cites contains in this form'
    for statistic in cited.keys() - stated:
        yield f"cites {statistic} without stating its value or percentile"

    for statistic, word in _inverted_claims(passage.text, cited):
        yield (
            f'says "{word}" about {statistic}, but a percentile of {cited[statistic].percentile} '
            "means more of them than most players in the position, which is a weakness"
        )

    for match in _NUMBER_WORD.finditer(text):
        yield f'contains "{match[0]}": numbers must be copied from the statistics as digits'
    for match in _UNSUPPORTED.finditer(text):
        yield f'contains "{match[0]}", which the statistics do not support'
