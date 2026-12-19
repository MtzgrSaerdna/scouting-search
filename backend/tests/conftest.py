from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from testcontainers.community.postgres import PostgresContainer

COMPOSE_FILE = Path(__file__).parents[2] / "compose.yaml"


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """A disposable Postgres with pgvector, using the image that runs on the server."""
    image = yaml.safe_load(COMPOSE_FILE.read_text())["services"]["db"]["image"]
    with PostgresContainer(image, driver=None) as postgres:
        yield postgres.get_connection_url()
