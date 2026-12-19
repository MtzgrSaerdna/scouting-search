import logging
from argparse import ArgumentParser
from collections.abc import Sequence
from pathlib import Path

from scouting_search.application.import_profiles import import_profiles
from scouting_search.infrastructure.migrate import migrate
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.infrastructure.wyscout import WyscoutOpenDataset
from scouting_search.presentation.settings import Settings


def main(arguments: Sequence[str] | None = None) -> None:
    """The command line. Settings come from the environment, as for the app."""
    parser = ArgumentParser(prog="scouting-search")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="bring the database schema up to date")
    wyscout = commands.add_parser(
        "import-wyscout", help="replace all player profiles with those of the Wyscout open dataset"
    )
    wyscout.add_argument("directory", type=Path, help="where the dataset was downloaded to")
    parsed = parser.parse_args(arguments)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    database_url = Settings().database_url
    if parsed.command == "migrate":
        migrate(database_url)
    else:
        count = import_profiles(
            WyscoutOpenDataset(parsed.directory), PostgresPlayerRepository(database_url)
        )
        print(f"Saved {count} player profiles")
