import logging
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

logger = logging.getLogger(__name__)


def migrate(database_url: str) -> None:
    """Brings the schema up to date.

    If a newer release has migrated the database already, leaves it alone: a rollback restores the
    previous release but not the database, and that release has to work with the newer schema.
    """
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    known = {script.revision for script in ScriptDirectory.from_config(config).walk_revisions()}

    engine = create_engine(
        "postgresql+psycopg://", creator=lambda: psycopg.connect(database_url, connect_timeout=10)
    )
    with engine.begin() as connection:
        current = set(MigrationContext.configure(connection).get_current_heads())
        if unknown := current - known:
            logger.warning("The schema belongs to a newer release (%s)", ", ".join(unknown))
            return
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
