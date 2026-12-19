"""The trait graph: which traits a player has, and which passage of a report supports each"""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE trait_extraction (
            player_id bigint NOT NULL,
            competition text NOT NULL,
            season text NOT NULL,
            basis jsonb NOT NULL,
            passages jsonb NOT NULL,
            model text NOT NULL,
            cost_usd numeric NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (player_id, competition, season),
            FOREIGN KEY (player_id, competition, season) REFERENCES synthetic_report
                ON DELETE CASCADE
        )
        """
    )
    op.execute(
        """
        CREATE TABLE player_trait (
            player_id bigint NOT NULL,
            competition text NOT NULL,
            season text NOT NULL,
            trait text NOT NULL,
            passage smallint NOT NULL CHECK (passage >= 1),
            PRIMARY KEY (player_id, competition, season, trait),
            FOREIGN KEY (player_id, competition, season) REFERENCES trait_extraction
                ON DELETE CASCADE
        )
        """
    )
    op.execute("CREATE INDEX ON player_trait (trait)")
    # A release that does not know traits replaces reports without touching their traits. The view
    # leaves those out, so nothing depends on which release did it.
    op.execute(
        """
        CREATE VIEW current_trait_extraction AS
        SELECT extraction.* FROM trait_extraction extraction
        JOIN current_synthetic_report report USING (player_id, competition, season)
        WHERE extraction.basis = report.basis AND extraction.passages = report.passages
        """
    )
    for target, comment in {
        "TABLE trait_extraction": "The reports that were searched for traits, also if none was "
        "found",
        "COLUMN trait_extraction.basis": "Copied from the report when the traits were extracted",
        "COLUMN trait_extraction.passages": "Copied from the report when the traits were extracted",
        "TABLE player_trait": "The edges between players and traits. The vocabulary is defined in "
        "the code. Read them together with current_trait_extraction",
        "COLUMN player_trait.passage": "The passage of the report that supports the trait. The "
        "first one has number 1",
        "VIEW current_trait_extraction": "The extractions whose report is current and has not been "
        "replaced since. Use only these",
    }.items():
        op.execute(f"COMMENT ON {target} IS '{comment}'")
