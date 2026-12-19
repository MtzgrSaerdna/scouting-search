from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from decimal import Decimal

from scouting_search.application.language_model import LanguageModel, Request
from scouting_search.application.paid_run import PaidRun
from scouting_search.application.player_repository import PlayerRepository
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.report_selection import select_for_reports
from scouting_search.domain.statistics import StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport, find_problems

MAX_OUTPUT_TOKENS = 4000

_INSTRUCTIONS = """\
You write short scouting reports about football players in English. The only thing you know about \
a player is the list of statistics in the message. The player is a real person, so a report must \
not contain anything that these statistics do not show.

Content
- Write 3 to 5 passages with 130 to 200 words in total. Each passage covers one aspect of the \
playing style, such as creating chances, build-up play, dribbling or defending.
- Describe what is typical of the player: above all the statistics that are high or low for the \
position, weaknesses included. Leave out what is average, unless little else is left.
- Use the words a scout would search for, such as "crosses a lot" or "reliable in build-up play", \
if the statistics support them.
- Refer to the player as "he" or by position. You do not know his name, club or age.
- Do not write about character, mentality, leadership, injuries, private life, potential, \
experience, speed, physique, tactics or anything else that is not measured.
- Describe what happened, never why. Do not give reasons or intentions, and do not explain one \
statistic with another: "has few aerial duels", not "avoids aerial duels"; no "which is \
understandable", "because" or "reads the game well".
- The wording must fit the percentile. Below the 30th a value is low, from the 70th it is high, \
and anything between is average. Never write "only", "just" or "few" about a value from the 50th \
percentile, nor "many" or "a lot" about one below it.

Numbers
- For each passage, list the names of the statistics that it is based on.
- State the value or the percentile of every statistic you list, and use no other numbers. Copy \
them exactly, as digits, without rounding or calculating: "3.21 crosses per 90 minutes", "34.5% of \
his crosses", "81st percentile". Write percentiles only in this ordinal form, after the value: \
"a shot accuracy of 54.2% (93rd percentile)".
- Do not use number words such as "two", "twice" or "half of".

Meaning of the statistics
- A percentile is the share of players in the same position with a lower value. It says how high \
a value is, not how good. For fouls, dangerous losses and goals conceded, low is good. Many \
defensive actions can also mean that the team defends a lot, so describe them as activity.
- Values named per_90 are counts per 90 minutes. The others are rates in percent.
- key_passes led to a shot, but not to a goal. progressive_passes are accurate and bring the ball \
clearly closer to the opponent's goal. crosses are from open play only.
- dangerous_losses are losses of the ball in dangerous areas. A high percentile is a weakness: he \
loses the ball there more often than most, never "rarely". accelerations are runs with the ball \
at an increased tempo, and say nothing about how fast the player is.
- defensive_duels are against an opponent with the ball. Win rates leave out undecided duels.
- goalkeeper_exits are actions in which the goalkeeper leaves the goal line."""


@dataclass(frozen=True)
class Draft:
    """A scouting report that consists of passages."""

    passages: tuple[Passage, ...]


@dataclass(frozen=True)
class Result:
    profile: PlayerProfile
    report: SyntheticReport | None
    """None if every draft was rejected."""
    problems: Sequence[str]
    """Why the last draft was rejected."""
    cost_usd: Decimal


def missing_reports(repository: PlayerRepository) -> list[PlayerProfile]:
    """The selected profiles without a report that still describes them, in a fixed order."""
    finished = {_key(report.profile) for report in repository.current_reports()}
    selected = select_for_reports(repository.profiles())
    return [profile for profile in selected if _key(profile) not in finished]


def generate_reports(
    profiles: Iterable[PlayerProfile],
    model: LanguageModel,
    repository: PlayerRepository,
    max_cost_usd: Decimal,
) -> Iterator[Result]:
    """Generates and saves one report after the other, so that an interruption loses at most one.

    Raises SpendingCapReached before the total cost could exceed the maximum, and passes on
    LanguageModelUnavailable.
    """
    run = PaidRun(model, max_cost_usd)
    for profile in profiles:

        def problems(draft: Draft, profile: PlayerProfile = profile) -> list[str]:
            return find_problems(draft.passages, profile)

        outcome = run.ask(report_request(profile), problems)
        report = None
        if outcome.value:
            report = SyntheticReport(profile, outcome.value.passages, model.name, outcome.cost_usd)
            repository.save_report(report)
        yield Result(profile, report, outcome.problems, outcome.cost_usd)


def report_request(profile: PlayerProfile) -> Request[Draft]:
    """Asks for a report without saying who the player is, so that the model cannot add what it
    knows about him from elsewhere."""
    position = profile.position.replace("_", "-")
    lines = [
        f"Position: {position}",
        f"Played: {profile.minutes} minutes in {profile.matches} matches",
        f"Statistics, with the percentile among players in the position {position}:",
    ]
    for statistic, value in profile.statistics.items():
        unit = "%" if statistic.is_rate else ""
        rank = f"{_ordinal(value.percentile)} percentile, {_level(value)}"
        lines.append(f"- {statistic}: {value.value}{unit} ({rank})")
    return Request(_INSTRUCTIONS, "\n".join(lines), Draft, MAX_OUTPUT_TOKENS)


def _key(profile: PlayerProfile) -> tuple[int, str, str]:
    return profile.player.id, profile.competition, profile.season.name


def _ordinal(number: int) -> str:
    if number % 100 in (11, 12, 13):
        return f"{number}th"
    suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def _level(value: StatisticValue) -> str:
    if value.is_high:
        return "very high" if value.percentile >= 90 else "high"
    if value.is_low:
        return "very low" if value.percentile < 10 else "low"
    return "average"
