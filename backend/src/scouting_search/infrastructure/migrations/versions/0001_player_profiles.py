"""Player profiles

Migrations must also work with the previous release, because a rollback does not undo them.
"""

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        """
        CREATE TABLE player (
            id bigint PRIMARY KEY,
            name text NOT NULL,
            full_name text NOT NULL,
            birth_date date NOT NULL,
            nationality text NOT NULL,
            foot text,
            height_cm smallint
        )
        """
    )
    op.execute(
        """
        CREATE TABLE player_profile (
            player_id bigint NOT NULL REFERENCES player,
            competition text NOT NULL,
            season text NOT NULL,
            clubs text[] NOT NULL,
            position text NOT NULL,
            position_share double precision,
            age smallint NOT NULL,
            minutes integer NOT NULL,
            matches integer NOT NULL,
            totals jsonb NOT NULL,
            statistics jsonb NOT NULL,
            PRIMARY KEY (player_id, competition, season)
        )
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN player_profile.statistics IS
        'By name: {"value": number, "percentile": share of lower values within the position}'
        """
    )
