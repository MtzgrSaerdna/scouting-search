import logging
from argparse import ArgumentParser
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from scouting_search.application.embed_reports import embed_reports
from scouting_search.application.generate_reports import (
    generate_reports,
    missing_reports,
    report_request,
)
from scouting_search.application.import_profiles import import_profiles
from scouting_search.application.language_model import LanguageModel, LanguageModelUnavailable
from scouting_search.application.paid_run import SpendingCapReached
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.infrastructure import embedding_model
from scouting_search.infrastructure.claude import (
    PRICES,
    ClaudeLanguageModel,
    estimate_input_tokens,
)
from scouting_search.infrastructure.migrate import migrate
from scouting_search.infrastructure.onnx_embedder import OnnxEmbedder
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.infrastructure.wyscout import WyscoutOpenDataset
from scouting_search.presentation.settings import Settings

# Assumptions until real reports have been paid for: about 200 words with their structure, some
# reasoning, and one rejected draft in five.
ESTIMATED_OUTPUT_TOKENS = 1000
ESTIMATED_DRAFTS_PER_REPORT = Decimal("1.2")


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
            _print_estimate(profiles)
            if parsed.max_cost is None:
                print("\nNothing has been generated or paid for. To do so, add --max-cost <USD>")
            else:
                _generate(profiles, settings, repository, parsed.max_cost)
        case "embed-reports":
            embedding_model.download(settings.embedding_model_directory)
            embedder = OnnxEmbedder(settings.embedding_model_directory)
            print(f"Embedded {embed_reports(embedder, repository)} reports")


def _print_estimate(profiles: Sequence[PlayerProfile]) -> None:
    tokens = sum(estimate_input_tokens(report_request(profile)) for profile in profiles)
    drafts = ESTIMATED_DRAFTS_PER_REPORT
    print(
        f"\nRough estimate for {len(profiles)} reports, from their actual prompts of about "
        f"{tokens // len(profiles)} tokens.\nAssumes {ESTIMATED_OUTPUT_TOKENS} output tokens per "
        f"draft and {drafts} drafts per report:"
    )
    for model, price in PRICES.items():
        cost = price.cost(tokens, ESTIMATED_OUTPUT_TOKENS * len(profiles)) * drafts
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


def _language_model(settings: Settings) -> LanguageModel:
    if not settings.claude_api_key:
        raise SystemExit("Set CLAUDE_API_KEY in the .env file of the repository, see the README")
    return ClaudeLanguageModel(settings.claude_api_key.get_secret_value(), settings.claude_model)
