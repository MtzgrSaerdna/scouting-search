"""Documents that a person needs to check an evaluation."""

import hashlib
from collections.abc import Iterable, Sequence

from scouting_search.application.evaluate import SearchEvaluation
from scouting_search.domain.evaluation import (
    EvaluationQuery,
    EvaluationSet,
    Language,
    passes_filters,
    rule_limits,
)
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.search_criteria import SearchCriteria, StatisticPreference
from scouting_search.domain.shortlist import Claim, Evidence, StatisticEvidence
from scouting_search.domain.statistics import Level, Statistic
from scouting_search.domain.synthetic_report import SYNTHETIC_LABEL

CLAIMS_PER_LANGUAGE = 20


def expected_results(evaluation_set: EvaluationSet, profiles: Sequence[PlayerProfile]) -> str:
    """In Markdown, for the maintainer to review."""
    state = "reviewed" if evaluation_set.reviewed else "**not reviewed yet**"
    parts = [
        f"""\
# Expected results of the evaluation

Generated from [queries.toml](queries.toml) by `scouting-search evaluate --expected-results`. Edit \
that file, not this one. State: {state}.

For each query, please check:

1. Is the German query a fair translation?
2. Would a scout accept the filters as the only correct reading?
3. Does the rule express the wish, and do the players look right to you?

**The rule.** A player is expected if he has a current report, passes the filters, and meets every \
condition. The limits are the same for all queries. With one condition, high means from the 70th \
percentile and low means below the 30th. With several, high means from the 50th and low means \
below the 50th. Percentiles compare all profiles in the same position, not only those with a \
report. The tables show each statistic as value (percentile).

**Why recall will look better than it is.** The ranking uses percentiles, too. Where the rule and \
the criteria share a statistic, the expected players have an advantage by construction. These \
statistics are marked with \\*. If few players match the filters, most of them are on the \
shortlist of ten whatever the ranking does.
"""
    ]
    parts += [_expected(number, q, profiles) for number, q in enumerate(evaluation_set.queries, 1)]
    return "\n".join(parts)


def _expected(number: int, query: EvaluationQuery, profiles: Sequence[PlayerProfile]) -> str:
    expected = {(player.id, player.competition) for player in query.expected}
    matching = [profile for profile in profiles if passes_filters(profile, query.criteria)]
    players = [p for p in matching if (p.player.id, p.competition) in expected]
    lines = [
        f"## {number}. {query.name}",
        "",
        f"- English: {query.texts[Language.ENGLISH]}",
        f"- German: {query.texts[Language.GERMAN]}",
        f"- Filters: {_filters(query.criteria)}",
    ]
    if query.unsupported:
        wishes = ", ".join(wish.wish for wish in query.unsupported)
        lines.append(f"- To be reported as not applied: {wishes}")
    conditions = " and ".join(_condition(preference, query) for preference in query.rule)
    lines.append(f"- Rule: {conditions}")
    others = [p for p in query.criteria.statistics if p.statistic not in query.shared_statistics]
    if others:
        names = ", ".join(f"{_words(p.statistic)} ({p.preferred})" for p in others)
        lines.append(f"- Also used to rank without a language model: {names}")
    if query.note:
        lines.append(f"- Note: {query.note}")
    lines += ["", f"**{len(players)} expected, of {len(matching)} who match the filters.**"]
    if players:
        rows = [_player_cells(profile, query) for profile in players]
        lines += ["", _table_row(rows[0]), _table_row("---" for _ in rows[0])]
        lines += [_table_row(row.values()) for row in rows]
    return "\n".join([*lines, ""])


def _player_cells(profile: PlayerProfile, query: EvaluationQuery) -> dict[str, str]:
    """By column. Of the master data, only what the query filters by."""
    player, criteria = profile.player, query.criteria
    cells = {"Player": player.name, "Club": ", ".join(profile.clubs)}
    if criteria.competitions:
        cells["Competition"] = profile.competition
    if len(criteria.positions) > 1:
        cells["Position"] = _words(profile.position)
    if criteria.feet:
        cells["Foot"] = player.foot or "unknown"
    if criteria.min_age is not None or criteria.max_age is not None:
        cells["Age"] = str(profile.age)
    if criteria.min_height_cm is not None or criteria.max_height_cm is not None:
        cells["Height"] = f"{player.height_cm} cm"
    if criteria.min_minutes is not None or criteria.max_minutes is not None:
        cells["Minutes"] = str(profile.minutes)
    for preference in query.rule:
        value = profile.statistics[preference.statistic]
        cells[_words(preference.statistic)] = f"{value.value} ({value.percentile})"
    return cells


def _filters(criteria: SearchCriteria) -> str:
    parts = [
        _words(", ".join(values))
        for values in (criteria.positions, criteria.competitions)
        if values
    ]
    if criteria.feet:
        parts.append(f"foot {', '.join(criteria.feet)}")
    for name, lowest, highest in (
        ("age", criteria.min_age, criteria.max_age),
        ("height in cm", criteria.min_height_cm, criteria.max_height_cm),
        ("minutes", criteria.min_minutes, criteria.max_minutes),
    ):
        if lowest is not None:
            parts.append(f"{name} at least {lowest}")
        if highest is not None:
            parts.append(f"{name} at most {highest}")
    return "; ".join(parts) or "none"


def _condition(preference: StatisticPreference, query: EvaluationQuery) -> str:
    high, low = rule_limits(query.rule)
    limit = f"from {high}" if preference.preferred is Level.HIGH else f"below {low}"
    shared = "\\*" if preference.statistic in query.shared_statistics else ""
    return f"{_words(preference.statistic)}{shared} {limit}"


def _words(name: str | Statistic) -> str:
    return name.replace("_per_90", " per 90").replace("_", " ")


def _table_row(cells: Iterable[str]) -> str:
    return f"| {' | '.join(cells)} |"


def claims_sample(evaluations: Sequence[SearchEvaluation]) -> str:
    """In Markdown. The choice is arbitrary, but always the same for the same claims."""
    parts = [
        f"""\
# Sample of claims to judge

For each claim, read only its evidence and write yes, partly or no. Yes means that the evidence \
supports every part of the claim, and that the wording fits the percentile: low below the 30th, \
high from the 70th. A percentile says how high a value is, not how good. The report passages are \
synthetic: {SYNTHETIC_LABEL}
"""
    ]
    for language in Language:
        claims = [
            (evaluation, claim)
            for evaluation in evaluations
            if evaluation.language is language
            for player in evaluation.shortlist
            if player.rationale
            for claim in player.rationale.claims
        ]
        chosen = sorted(claims, key=lambda item: _arbitrary(*item))[:CLAIMS_PER_LANGUAGE]
        parts.append(f"## {language.capitalize()}: {len(chosen)} of {len(claims)} claims\n")
        parts += [_claim(number, *item, language=language) for number, item in enumerate(chosen, 1)]
    return "\n".join(parts)


def _arbitrary(evaluation: SearchEvaluation, claim: Claim) -> str:
    evidence = " ".join(_evidence(item) for item in claim.evidence)
    return hashlib.sha256(f"{evaluation.query.name} {claim.text} {evidence}".encode()).hexdigest()


def _claim(number: int, evaluation: SearchEvaluation, claim: Claim, language: Language) -> str:
    return "\n".join(
        [
            f"### {number}. {claim.text}",
            "",
            f"Query: {evaluation.query.texts[language]}",
            "",
            *(f"- {_evidence(item)}" for item in claim.evidence),
            "",
            "Supported:",
            "",
        ]
    )


def _evidence(evidence: Evidence) -> str:
    if isinstance(evidence, StatisticEvidence):
        value = evidence.value
        return f"{evidence.statistic}: {value.value}, percentile {value.percentile}"
    return f"Synthetic report: {evidence.text}"
