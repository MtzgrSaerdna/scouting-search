import logging

import psycopg

logger = logging.getLogger(__name__)


def is_ready(database_url: str) -> bool:
    """Whether Postgres accepts connections and offers the pgvector extension."""
    try:
        with psycopg.connect(database_url, connect_timeout=2) as connection:
            offered = connection.execute(
                "SELECT 1 FROM pg_available_extensions WHERE name = 'vector'"
            ).fetchone()
    except psycopg.Error as error:
        logger.warning("Postgres is not reachable: %s", error)
        return False
    return offered is not None
