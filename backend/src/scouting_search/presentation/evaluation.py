"""The command that measures the quality of the search and shows the result."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from scouting_search.application.embedder import Embedder
from scouting_search.application.evaluate import (
    RankingResult,
    SearchEvaluation,
    Share,
    Summary,
    evaluate_ranking,
    evaluate_search,
    follows_from_rule,
    players_by_rule,
    same_players,
    summarize,
    unanswered_requests,
)
from scouting_search.application.language_model import (
    Answer,
    LanguageModel,
    LanguageModelUnavailable,
    Request,
)
from scouting_search.application.paid_run import CappedLanguageModel
from scouting_search.application.player_repository import PlayerRepository
from scouting_search.application.search_players import Justification
from scouting_search.domain.evaluation import EvaluationSet, Language
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.infrastructure.claude import PRICES, estimate_input_tokens, highest_cost
from scouting_search.infrastructure.evaluation_set import load_evaluation_set
from scouting_search.infrastructure.saved_answers import AnswerSavingLanguageModel
from scouting_search.presentation.evaluation_documents import claims_sample, expected_results

# Assumptions until a real evaluation has been paid for. Both include some reasoning.
ESTIMATED_CRITERIA_TOKENS = 500
ESTIMATED_RATIONALES_TOKENS = 2000


@dataclass(frozen=True)
class Options:
    queries: Path
    answers: Path
    """The directory where the answers of the language model are kept."""
    max_cost: Decimal | None
    """In US dollars. Without it, nothing is sent to the language model."""
    claims_sample: Path | None = None
    expected_results: Path | None = None


class _NoLanguageModel:
    """Has no answers, so that only saved ones are used."""

    def __init__(self, name: str) -> None:
        self.name = name

    def ask[T](self, request: Request[T]) -> Answer[T]:
        raise LanguageModelUnavailable("This answer has not been saved")

    def highest_cost(self, request: Request[object]) -> Decimal:
        return Decimal(0)


def run_evaluation(
    options: Options,
    repository: PlayerRepository,
    embedder: Embedder,
    model_name: str,
    connect: Callable[[], LanguageModel],
) -> None:
    """Connects to the language model only if something has to be paid for."""
    if options.claims_sample and options.claims_sample.exists():
        raise SystemExit(f"{options.claims_sample} exists and may contain judgements. Remove it")
    evaluation_set = load_evaluation_set(options.queries)
    profiles = [report.profile for report in repository.current_reports()]
    _check_expected_players(evaluation_set, profiles)
    if options.expected_results:
        options.expected_results.write_text(
            expected_results(evaluation_set, profiles), encoding="utf-8"
        )
        print(f"Wrote {options.expected_results}\n")

    rankings = [evaluate_ranking(query, embedder, repository) for query in evaluation_set.queries]
    saved = AnswerSavingLanguageModel(_NoLanguageModel(model_name), options.answers)
    missing = [
        request
        for ranking in rankings
        for language in Language
        for request in unanswered_requests(ranking, language, saved, embedder, repository)
    ]
    total = sum(1 + bool(ranking.shortlist) for ranking in rankings) * len(Language)
    _print_estimate(missing, total, model_name)
    if not evaluation_set.reviewed:
        print("\nThe expected results have not been reviewed by the maintainer yet.")
    _print_rankings(rankings)

    model: LanguageModel = saved
    capped: CappedLanguageModel | None = None
    if missing:
        if options.max_cost is None:
            print(
                "\nNothing has been paid for. To measure the rest, add --max-cost <USD>. Answers "
                "are saved, so nothing is paid for twice"
            )
            return
        capped = CappedLanguageModel(connect(), options.max_cost)
        model = AnswerSavingLanguageModel(capped, options.answers)
        print(f"\nAsking {model.name}, for at most ${options.max_cost}", flush=True)
    try:
        evaluations = [
            evaluate_search(query, language, model, embedder, repository)
            for query in evaluation_set.queries
            for language in Language
        ]
    except LanguageModelUnavailable as error:
        raise SystemExit(
            f"{error}\nFinished answers are saved. Run the same command again to continue"
        ) from error
    finally:
        if capped:
            print(capped.spending)
    _print_measures(evaluations, model_name)

    if options.claims_sample:
        options.claims_sample.write_text(claims_sample(evaluations), encoding="utf-8")
        print(f"\nWrote {options.claims_sample}, for a person to judge")


def _check_expected_players(
    evaluation_set: EvaluationSet, profiles: Sequence[PlayerProfile]
) -> None:
    """Otherwise the result would say more about the data than about the search."""
    problems = [
        f"{query.name}: the rule gives "
        f"{', '.join(p.name for p in players_by_rule(query, profiles)) or 'nobody'}"
        for query in evaluation_set.queries
        if not follows_from_rule(query, profiles)
    ]
    if problems:
        raise SystemExit(
            "The expected players do not follow from the rules and the profiles in this database. "
            "Load the same reports, or correct the evaluation set:\n" + "\n".join(problems)
        )


def _print_estimate(missing: Sequence[Request[object]], total: int, model_name: str) -> None:
    if not missing:
        print("All answers of the language model are saved, so this costs nothing")
        return
    saved = total - len(missing)
    print(f"{len(missing)} requests are missing, {max(saved, 0)} are saved. Rough estimate:")
    tokens = sum(estimate_input_tokens(request) for request in missing)
    output = sum(
        ESTIMATED_RATIONALES_TOKENS
        if request.answer is Justification
        else ESTIMATED_CRITERIA_TOKENS
        for request in missing
    )
    # What is saved belongs to one model, so the others can only be compared beforehand.
    for name, price in PRICES.items():
        if name == model_name or saved <= 0:
            longest = sum(highest_cost(request, price) for request in missing)
            print(
                f"  {name:<18} ${price.cost(tokens, output):.2f}, or ${longest:.2f} if every "
                "answer had the greatest length"
            )


def _print_rankings(rankings: Sequence[RankingResult]) -> None:
    print(
        "\nRanking with the criteria of the evaluation set. Uses no language model, so it does "
        "not measure the whole search\n"
        f"  {'':<33}{'matching':>9}{'expected':>9}{'recall@10':>10}{'by chance':>10}"
        f"{'style only':>11}{'shared':>7}"
    )
    for ranking in rankings:
        query = ranking.query
        print(
            f"  {query.name:<33}{ranking.matching:>9}{len(query.expected):>9}"
            f"{_percent(ranking.recall):>10}{_percent(ranking.recall_by_chance):>10}"
            f"{_percent(ranking.recall_by_style):>11}"
            f"{f'{len(query.shared_statistics)}/{len(query.rule)}':>7}"
        )
    print(
        f"  {'Mean':<33}{'':>18}{_percent(_mean([r.recall for r in rankings])):>10}"
        f"{_percent(_mean([r.recall_by_chance for r in rankings])):>10}"
        f"{_percent(_mean([r.recall_by_style for r in rankings])):>11}\n"
        "  Shared: statistics of the rule that the ranking uses, too. They make the recall "
        "optimistic"
    )


def _print_measures(evaluations: Sequence[SearchEvaluation], model_name: str) -> None:
    by_language = {
        language: [e for e in evaluations if e.language is language] for language in Language
    }
    english, german = (summarize(by_language[language]) for language in Language)

    def shares(title: str, choose: Callable[[Summary], Share]) -> None:
        first, second = choose(english), choose(german)
        _print_row(
            title,
            f"{first.part}/{first.total}",
            f"{second.part}/{second.total}",
            _gap(first.value, second.value),
        )

    print(f"\nWhole search with {model_name}. Language gap: German minus English, in points")
    _print_row("", "English", "German", "Gap")
    print("Criteria accuracy")
    shares("Queries with all filters right", lambda s: s.queries_with_right_filters)
    shares("Filters right", lambda s: s.filters_right)
    _print_row("Filters invented", str(english.filters_invented), str(german.filters_invented), "")
    shares("Unsupported wishes reported", lambda s: s.wishes_reported)
    shares("Statistics of the rule chosen", lambda s: s.rule_statistics_chosen)
    print("Shortlist")
    _print_row(
        "Recall@10",
        _percent(english.recall),
        _percent(german.recall),
        _gap(english.recall, german.recall),
    )
    shares("Empty shortlist stayed empty", lambda s: s.empty_shortlists)
    print("Evidence validity, checked automatically: references and numbers")
    shares("Rationales accepted", lambda s: s.rationales_accepted)
    _print_row("Claims in them", str(english.claims), str(german.claims), "")
    print(
        "Whether the evidence supports the words of a claim is not checked. A person has to judge "
        "that, see --claims-sample"
    )
    common = _mean([same_players(*pair) for pair in zip(*by_language.values(), strict=True)])
    print(f"Players that both languages find: {_percent(common)} of those that either finds")
    _print_problems(evaluations, english, german)


def _print_problems(
    evaluations: Sequence[SearchEvaluation], english: Summary, german: Summary
) -> None:
    print("\nDetails")
    for evaluation in evaluations:
        name = f"{evaluation.language.capitalize()} {evaluation.query.name}"
        recall = _percent(evaluation.recall)
        filters = evaluation.filters
        if filters is None:
            print(f"  {name}: no criteria, {evaluation.problem}")
            continue
        problems = [
            f"{filter} {kind}"
            for kind in ("wrong", "missed", "invented")
            for filter in getattr(filters, kind)
        ]
        if evaluation.wishes_reported < len(evaluation.query.unsupported):
            problems.append(f"reported as not applied: {evaluation.not_applied}")
        print(f"  {name}: {'; '.join([*problems, f'recall {recall}'])}")
    for problem, count in (english.rejections + german.rejections).most_common():
        print(f"  {count} x {problem}")


def _print_row(title: str, *cells: str) -> None:
    print(f"  {title:<33}" + "".join(f"{cell:>9}" for cell in cells))


def _percent(share: float | None) -> str:
    return "-" if share is None else f"{share:.0%}"


def _gap(english: float | None, german: float | None) -> str:
    return "-" if english is None or german is None else f"{(german - english) * 100:+.0f}"


def _mean(values: Sequence[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None
