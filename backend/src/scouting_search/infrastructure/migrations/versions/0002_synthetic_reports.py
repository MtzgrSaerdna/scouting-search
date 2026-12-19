"""Synthetic reports and their embeddings"""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE synthetic_report (
            player_id bigint NOT NULL,
            competition text NOT NULL,
            season text NOT NULL,
            basis jsonb NOT NULL,
            passages jsonb NOT NULL,
            model text NOT NULL,
            cost_usd numeric NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            embedding vector(384),
            embedding_model text,
            PRIMARY KEY (player_id, competition, season),
            FOREIGN KEY (player_id, competition, season) REFERENCES player_profile
                ON DELETE CASCADE,
            CHECK ((embedding IS NULL) = (embedding_model IS NULL))
        )
        """
    )
    for target, comment in {
        "TABLE synthetic_report": "Generated from statistics, not written by scouts. "
        "Always label them as synthetic, see ADR 0002",
        "COLUMN synthetic_report.basis": "What the profile contained when the report was generated",
        "COLUMN synthetic_report.passages": '[{"text": text, "statistics": [name]}]',
    }.items():
        op.execute(f"COMMENT ON {target} IS '{comment}'")
    op.execute(
        """
        CREATE VIEW current_synthetic_report AS
        SELECT report.* FROM synthetic_report report
        JOIN player_profile profile USING (player_id, competition, season)
        WHERE basis = jsonb_build_object(
            'position', position, 'minutes', minutes, 'matches', matches, 'statistics', statistics
        )
        """
    )
    op.execute(
        """
        COMMENT ON VIEW current_synthetic_report IS
        'The reports that still describe their profile. Search only in these'
        """
    )
