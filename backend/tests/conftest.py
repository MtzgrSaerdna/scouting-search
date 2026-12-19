from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
import yaml
from testcontainers.community.postgres import PostgresContainer

from scouting_search.infrastructure.migrate import migrate

COMPOSE_FILE = Path(__file__).parents[2] / "compose.yaml"


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """A disposable Postgres with pgvector, using the image that runs on the server."""
    image = yaml.safe_load(COMPOSE_FILE.read_text())["services"]["db"]["image"]
    with PostgresContainer(image, driver=None) as postgres:
        yield postgres.get_connection_url()


@pytest.fixture
def empty_database_url(database_url: str) -> str:
    """A new database for one test on the shared server. It disappears with the server."""
    name = f"test_{uuid4().hex}"
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(f"CREATE DATABASE {name}".encode())
    return database_url.rsplit("/", 1)[0] + "/" + name


@pytest.fixture
def migrated_database_url(empty_database_url: str) -> str:
    """Like empty_database_url, with the current schema."""
    migrate(empty_database_url)
    return empty_database_url
