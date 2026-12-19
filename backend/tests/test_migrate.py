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
