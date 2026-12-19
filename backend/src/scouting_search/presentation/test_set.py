"""The commands that compare versions of the ranking by the judgements of a person.

They never show who was found for a query, so that the person who judges stays unbiased.
"""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from scouting_search.application.embedder import Embedder
from scouting_search.application.find_for_test_set import find_for_query
from scouting_search.application.language_model import LanguageModel, LanguageModelUnavailable
from scouting_search.application.paid_run import CappedLanguageModel
from scouting_search.application.player_repository import PlayerRepository
from scouting_search.application.search_players import interpretation_request
from scouting_search.domain.evaluation import Language
from scouting_search.domain.relevance import (
    JUDGED_LANGUAGE,
    Version,
    anonymous_id,
    compare_versions,
    language_overlap,
    players_to_judge,
)
from scouting_search.infrastructure.claude import PRICES, estimate_input_tokens
from scouting_search.infrastructure.saved_answers import AnswerSavingLanguageModel
from scouting_search.infrastructure.test_set_files import (
    InvalidFile,
    load_test_set,
    read_verdicts,
    read_version,
    write_judgement_sheet,
    write_version,
)
from scouting_search.presentation.evaluation import ESTIMATED_CRITERIA_TOKENS

MIN_MATCHING = 20
"""With fewer players to choose from, more than half would be on the shortlist in any order."""


@dataclass(frozen=True)
class Files:
    directory: Path

    @property
    def queries(self) -> Path:
        return self.directory / "queries.toml"

    @property
    def shortlists(self) -> Path:
        return self.directory / "shortlists"

    @property
    def answers(self) -> Path:
        return self.directory / "answers"


def save_shortlists(
    name: str,
    files: Files,
    max_cost: Decimal | None,
    repository: PlayerRepository,
    embedder: Embedder,
    model_name: str,
    connect: Callable[[], LanguageModel],
) -> None:
    """Connects to the language model only if a highest cost is given."""
    test_set = load_test_set(files.queries)
    if max_cost is None:
        requests = [
            interpretation_request(query.texts[language])
            for query in test_set.queries
            for language in Language
        ]
        tokens = sum(estimate_input_tokens(request) for request in requests)
        cost = PRICES[model_name].cost(tokens, ESTIMATED_CRITERIA_TOKENS * len(requests))
        print(
            f"Rough estimate for {len(requests)} requests to {model_name}: ${cost:.2f}, or less if "
            "answers are saved.\nNothing has been paid for or recorded. To do so, add "
            "--max-cost <USD>"
        )
        return
    if not test_set.fixed:
        raise SystemExit(f"The test set is not complete yet, see {files.queries}")
    if (files.shortlists / f"{name}.json").exists():
        raise SystemExit(f"{name} has been recorded already. Each version is evaluated only once")

    capped = CappedLanguageModel(connect(), max_cost)
    model = AnswerSavingLanguageModel(capped, files.answers)
    try:
        findings = [
            find_for_query(query, language, model, embedder, repository)
            for query in test_set.queries
            for language in Language
        ]
    except LanguageModelUnavailable as error:
        raise SystemExit(
            f"{error}\nFinished answers are saved. Run the same command again to continue"
        ) from error
    finally:
        print(capped.spending)

    judged = {query.name for query in test_set.queries if query.judged}
    too_few = [
        f"{finding.found.query}: {finding.matching}"
        for finding in findings
        if finding.found.query in judged
        and finding.found.language is JUDGED_LANGUAGE
        and finding.matching < MIN_MATCHING
    ]
    if too_few:
        problem = f"Fewer than {MIN_MATCHING} players pass the filters of " + ", ".join(too_few)
        if not any(files.shortlists.glob("*.json")):
            raise SystemExit(f"{problem}\nNothing has been recorded. Replace these queries first")
        print(f"Warning: {problem}")
    version = Version(name, tuple(finding.found for finding in findings))
    print(f"Wrote {write_version(version, test_set, model_name, files.shortlists)}")


def export_judgements(
    path: Path, before: str, after: str, files: Files, repository: PlayerRepository
) -> None:
    try:
        test_set = load_test_set(files.queries)
        versions = [read_version(name, test_set, files.shortlists) for name in (before, after)]
        profiles = {profile.key: profile for profile in repository.profiles()}
        rows = [(q, profiles[player]) for q, player in players_to_judge(test_set, versions)]
        write_judgement_sheet(rows, path)
    except InvalidFile as error:
        raise SystemExit(str(error)) from None
    except KeyError as error:
        raise SystemExit(f"The player profile {error} is not in this database") from None
    except FileExistsError:
        raise SystemExit(f"{path} exists already, and may contain judgements") from None
    print(
        f"Wrote {len(rows)} players to {path}.\n"
        "For each row, ask: would you keep watching this player for this query? Enter as verdict:\n"
        "  2  fits\n  1  partly fits\n  0  does not fit\n"
        "Statistics are shown as value (P percentile). The percentile is the share of players in "
        "the same position with a lower value"
    )


def rate_judgements(path: Path, before: str, after: str, files: Files) -> None:
    try:
        test_set = load_test_set(files.queries)
        old, new = (read_version(name, test_set, files.shortlists) for name in (before, after))
        wanted = [anonymous_id(q, player) for q, player in players_to_judge(test_set, [old, new])]
        result = compare_versions(test_set, old, new, read_verdicts(path, wanted))
    except (InvalidFile, FileNotFoundError) as error:
        raise SystemExit(str(error)) from None

    print(f"Points, of 100%: {before} {result.before:.1%}, {after} {result.after:.1%}")
    print(f"{after} wins {result.won} queries, loses {result.lost} and ties {result.tied}")
    print(
        f"{after} is better by the rule set beforehand: a higher mean, and more queries won than "
        "lost"
        if result.is_better
        else f"{after} is not better by the rule set beforehand, so {before} stays"
    )
    print(f"{result.won + result.lost + result.tied} queries show a tendency, not proof")
    for version in (old, new):
        overlap = language_overlap(test_set, version)
        share = "-" if overlap is None else f"{overlap:.0%}"
        print(f"{version.name}: {share} of the players found in either language are found in both")
    unjudged = {query.name for query in test_set.queries if not query.judged}
    for version in (old, new):
        for found in version.found:
            if found.query in unjudged:
                print(
                    f"{version.name}, {found.query}, {found.language}: reported as not applied: "
                    f"{', '.join(found.not_applied) or 'nothing'}"
                )
