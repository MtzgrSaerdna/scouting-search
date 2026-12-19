"""What the language model has cost per day"""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE language_model_spending (
            day date PRIMARY KEY,
            spent_eur numeric NOT NULL
        )
        """
    )
    op.execute(
        """
        COMMENT ON TABLE language_model_spending IS
        'Cost of searching per day in UTC. Includes the highest cost of requests in progress'
        """
    )
