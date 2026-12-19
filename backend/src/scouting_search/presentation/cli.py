import logging
from argparse import ArgumentParser
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from scouting_search.application.embed_reports import embed_reports
from scouting_search.application.extract_traits import extract_traits, extraction_request
from scouting_search.application.generate_reports import (
    generate_reports,
    missing_reports,
    report_request,
)
from scouting_search.application.import_profiles import import_profiles
from scouting_search.application.language_model import (
    LanguageModel,
    LanguageModelUnavailable,
    Request,
)
from scouting_search.application.paid_run import PaidRun, SpendingCapReached
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.synthetic_report import SyntheticReport
from scouting_search.domain.trait import VOCABULARY
from scouting_search.domain.trait_review import DEFAULT_SAMPLE, measure_quality, select_for_review
from scouting_search.infrastructure import embedding_model
from scouting_search.infrastructure.claude import (
    PRICES,
    ClaudeLanguageModel,
    estimate_input_tokens,
)
from scouting_search.infrastructure.migrate import migrate
from scouting_search.infrastructure.onnx_embedder import OnnxEmbedder
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.infrastructure.trait_review_file import (
    InvalidReview,
    read_review,
    write_review,
)
from scouting_search.infrastructure.wyscout import WyscoutOpenDataset
from scouting_search.presentation.evaluation import Options, run_evaluation
from scouting_search.presentation.settings import Settings

# Assumptions until real reports have been paid for: about 200 words with their structure, some
# reasoning, and one rejected draft in five.
ESTIMATED_OUTPUT_TOKENS = 1000
ESTIMATED_DRAFTS_PER_REPORT = Decimal("1.2")
# Likewise for traits: about six of them, some reasoning, and one rejected answer in ten.
ESTIMATED_TRAIT_OUTPUT_TOKENS = 500
ESTIMATED_ANSWERS_PER_REPORT = Decimal("1.1")

EVALUATION = Path("../evaluation")
"""Relative to backend/, where the commands of the README run."""


def main(arguments: Sequence[str] | None = None) -> None:
    """The command line. Settings come from the environment, as for the app."""
    parser = ArgumentParser(prog="scouting-search")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="bring the database schema up to date")
    wyscout = commands.add_parser(
        "import-wyscout", help="replace all player profiles with those of the Wyscout open dataset"
    )
    wyscout.add_argument("directory", type=Path, help="where the dataset was downloaded to")
    generate = commands.add_parser(
        "generate-reports",
        help="estimate the cost of the missing synthetic reports, and generate them if --max-cost "
        "is given",
    )
    generate.add_argument(
        "--max-cost", type=Decimal, metavar="USD", help="generate, and stop before exceeding this"
    )
    generate.add_argument("--limit", type=int, help="only this many reports, as a trial")
    commands.add_parser(
        "embed-reports", help="embed the synthetic reports that have no embedding yet"
    )
    extract = commands.add_parser(
        "extract-traits",
        help="estimate the cost of extracting the traits that are missing, and extract them if "
        "--max-cost is given",
    )
    extract.add_argument(
        "--max-cost", type=Decimal, metavar="USD", help="extract, and stop before exceeding this"
    )
    extract.add_argument("--limit", type=int, help="only from this many reports, as a trial")
    sample = commands.add_parser(
        "export-trait-sample", help="write extracted traits to a new CSV file for a manual review"
    )
    sample.add_argument("file", type=Path)
    sample.add_argument("--reports", type=int, default=DEFAULT_SAMPLE, help="default: %(default)s")
    rate = commands.add_parser("rate-traits", help="compute the quality from the reviewed file")
    rate.add_argument("file", type=Path)
    evaluate = commands.add_parser(
        "evaluate",
        help="measure the quality of the search: estimate the cost, rank without a language model, "
        "and measure the rest if --max-cost is given or all answers are saved",
    )
    evaluate.add_argument(
        "--max-cost", type=Decimal, metavar="USD", help="ask Claude, and stop before exceeding this"
    )
    evaluate.add_argument(
        "--queries", type=Path, default=EVALUATION / "queries.toml", help="the evaluation set"
    )
    evaluate.add_argument(
        "--answers", type=Path, default=EVALUATION / "answers", help="where answers are saved"
    )
    evaluate.add_argument(
        "--claims-sample", type=Path, metavar="FILE", help="write claims for a person to judge"
    )
    evaluate.add_argument(
        "--expected-results", type=Path, metavar="FILE", help="write the expected results to review"
    )
    parsed = parser.parse_args(arguments)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    settings = Settings()
    repository = PostgresPlayerRepository(settings.database_url)
    match parsed.command:
        case "migrate":
            migrate(settings.database_url)
        case "import-wyscout":
            count = import_profiles(WyscoutOpenDataset(parsed.directory), repository)
            print(f"Saved {count} player profiles")
        case "generate-reports":
            missing = missing_reports(repository)
            print(f"{len(missing)} reports are missing or outdated")
            profiles = missing[: parsed.limit]
            if not profiles:
                return
            _print_estimate(
                [report_request(profile) for profile in profiles],
                ESTIMATED_OUTPUT_TOKENS,
                ESTIMATED_DRAFTS_PER_REPORT,
            )
            if parsed.max_cost is None:
                print("\nNothing has been generated or paid for. To do so, add --max-cost <USD>")
            else:
                _generate(profiles, settings, repository, parsed.max_cost)
        case "embed-reports":
            embedding_model.download(settings.embedding_model_directory)
            embedder = OnnxEmbedder(settings.embedding_model_directory)
            print(f"Embedded {embed_reports(embedder, repository)} reports")
        case "extract-traits":
            unread = repository.reports_without_traits()
            print(f"{len(unread)} reports have not been searched for traits")
            reports = unread[: parsed.limit]
            if not reports:
                return
            _print_estimate(
                [extraction_request(report) for report in reports],
                ESTIMATED_TRAIT_OUTPUT_TOKENS,
                ESTIMATED_ANSWERS_PER_REPORT,
            )
            if parsed.max_cost is None:
                print("\nNothing has been extracted or paid for. To do so, add --max-cost <USD>")
            else:
                _extract(reports, settings, repository, parsed.max_cost)
        case "export-trait-sample":
            _export_sample(repository, parsed.file, parsed.reports)
        case "rate-traits":
            _rate(parsed.file)
        case "evaluate":
            embedding_model.download(settings.embedding_model_directory)
            run_evaluation(
                Options(
                    queries=parsed.queries,
                    answers=parsed.answers,
                    max_cost=parsed.max_cost,
                    claims_sample=parsed.claims_sample,
                    expected_results=parsed.expected_results,
                ),
                repository,
                OnnxEmbedder(settings.embedding_model_directory),
                settings.claude_model,
                # As for a search, and because a repeated request could be billed unnoticed.
                lambda: _language_model(settings, max_retries=0),
            )


def _print_estimate(
    requests: Sequence[Request[Any]], output_tokens: int, answers_per_report: Decimal
) -> None:
    tokens = sum(estimate_input_tokens(request) for request in requests)
    print(
        f"\nRough estimate for {len(requests)} reports, from their actual prompts of about "
        f"{tokens // len(requests)} tokens.\nAssumes {output_tokens} output tokens per answer and "
        f"{answers_per_report} answers per report:"
    )
    for model, price in PRICES.items():
        cost = price.cost(tokens, output_tokens * len(requests)) * answers_per_report
        print(f"  {model:<18} ${cost:.3f}")


def _generate(
    profiles: Sequence[PlayerProfile],
    settings: Settings,
    repository: PostgresPlayerRepository,
    max_cost: Decimal,
) -> None:
    model = _language_model(settings)
    print(f"\nGenerating with {model.name}, for at most ${max_cost}")
    spent, saved, rejected = Decimal(0), 0, 0
    stopped: Exception | None = None
    try:
        for number, result in enumerate(
            generate_reports(profiles, model, repository, max_cost), start=1
        ):
            profile = result.profile
            spent += result.cost_usd
            print(
                f"\n--- {number}/{len(profiles)} {profile.player.name}, {profile.position}, "
                f"{profile.competition}, ${result.cost_usd:.4f}"
            )
            if result.report:
                saved += 1
                print(result.report.text, flush=True)
            else:
                rejected += 1
                print("Every draft was rejected:", *result.problems, sep="\n- ", flush=True)
    except (SpendingCapReached, LanguageModelUnavailable) as error:
        stopped = error
    print(f"\nSaved {saved} reports, rejected {rejected}. Spent ${spent:.2f} on them")
    if stopped or rejected:
        reason = stopped or "Some reports are still missing."
        raise SystemExit(
            f"{reason}\nFinished reports are kept. Run the same command again to continue"
        )


def _extract(
    reports: Sequence[SyntheticReport],
    settings: Settings,
    repository: PostgresPlayerRepository,
    max_cost: Decimal,
) -> None:
    run = PaidRun(_language_model(settings), max_cost)
    print(f"\nExtracting with {run.model.name}, for at most ${max_cost}")
    saved, rejected = 0, 0
    stopped: Exception | None = None
    try:
        for number, result in enumerate(extract_traits(reports, run, repository), start=1):
            profile = result.report.profile
            print(
                f"\n--- {number}/{len(reports)} {profile.player.name}, {', '.join(profile.clubs)}, "
                f"{profile.position}, {profile.competition}, ${result.cost_usd:.4f}"
            )
            print(result.report.text)
            if result.traits:
                saved += 1
                found = [f"{t.trait} (passage {t.passage})" for t in result.traits.traits]
                print("\nTraits:", ", ".join(found) or "none", flush=True)
            else:
                rejected += 1
                print("\nEvery answer was rejected:", *result.problems, sep="\n- ", flush=True)
    except (SpendingCapReached, LanguageModelUnavailable) as error:
        stopped = error
    print(f"\nSaved the traits of {saved} reports, rejected {rejected}. Spent ${run.spent_usd:.2f}")
    if stopped or rejected:
        reason = stopped or "The traits of some reports are still missing."
        raise SystemExit(
            f"{reason}\nFinished reports are kept. Run the same command again to continue"
        )


def _export_sample(repository: PostgresPlayerRepository, path: Path, reports: int) -> None:
    sample = select_for_review(repository.current_traits(), reports)
    if not sample:
        raise SystemExit("There are no traits to review. Run extract-traits first")
    try:
        write_review(sample, path)
    except FileExistsError:
        raise SystemExit(f"{path} exists already, and may contain a review") from None
    print(f"Wrote the traits of {len(sample)} reports to {path}. The vocabulary:")
    for trait, meaning in VOCABULARY.items():
        print(f"  {trait:<24} {meaning.kind}: {meaning.statistic} is {meaning.level}")


def _rate(path: Path) -> None:
    try:
        quality = measure_quality(read_review(path))
    except (InvalidReview, FileNotFoundError) as error:
        raise SystemExit(str(error)) from None
    print(f"Reviewed {quality.passages} passages of {quality.reports} reports")
    wrong, missing = quality.wrong.total(), quality.missing.total()
    print(f"{quality.correct} traits are correct, {wrong} wrong and {missing} missing")
    print(f"Precision: {_percent(quality.precision)} of the extracted traits are correct")
    print(f"Recall: {_percent(quality.recall)} of the traits in the reports were extracted")
    for name, traits in (("Wrong", quality.wrong), ("Missing", quality.missing)):
        if traits:
            print(f"{name}:", ", ".join(f"{trait} ({n})" for trait, n in traits.most_common()))


def _percent(share: float | None) -> str:
    return "unknown" if share is None else f"{share:.0%}"


def _language_model(settings: Settings, max_retries: int = 2) -> LanguageModel:
    if not settings.claude_api_key:
        raise SystemExit("Set CLAUDE_API_KEY in the .env file of the repository, see the README")
    return ClaudeLanguageModel(
        settings.claude_api_key.get_secret_value(), settings.claude_model, max_retries=max_retries
    )
