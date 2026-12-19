import re
from pathlib import Path

import psycopg

from scouting_search.infrastructure.migrate import migrate


def test_a_new_database_gets_the_vector_extension_and_the_schema(empty_database_url: str) -> None:
    migrate(empty_database_url)

    with psycopg.connect(empty_database_url) as connection:
        assert connection.execute("SELECT '[1,2]'::vector <-> '[1,4]'").fetchone() == (2,)
        assert connection.execute("SELECT count(*) FROM player_profile").fetchone() == (0,)


def test_migrating_again_changes_nothing(migrated_database_url: str) -> None:
    with psycopg.connect(migrated_database_url) as connection:
        connection.execute("INSERT INTO player VALUES (1, 'A', 'A A', '1990-01-01', 'X')")

    migrate(migrated_database_url)

    with psycopg.connect(migrated_database_url) as connection:
        assert connection.execute("SELECT count(*) FROM player").fetchone() == (1,)


def test_a_previous_release_accepts_the_schema_of_a_newer_one(migrated_database_url: str) -> None:
    """A rollback restores the images but not the database."""
    with psycopg.connect(migrated_database_url) as connection:
        connection.execute("UPDATE alembic_version SET version_num = 'from-the-future'")

    migrate(migrated_database_url)

    with psycopg.connect(migrated_database_url) as connection:
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    assert version == ("from-the-future",)


def test_the_export_contains_every_table_with_finished_data(migrated_database_url: str) -> None:
    script = (Path(__file__).parents[2] / "scripts/export-data.sh").read_text()
    exported = re.search(r"^tables=\((.*)\)$", script, re.MULTILINE)
    with psycopg.connect(migrated_database_url) as connection:
        rows = connection.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        tables = {name for (name,) in rows}

    # What has been spent belongs to the server, so loading data there must not replace it.
    not_exported = {"alembic_version", "language_model_spending"}
    assert exported
    assert set(exported[1].split()) == tables - not_exported
