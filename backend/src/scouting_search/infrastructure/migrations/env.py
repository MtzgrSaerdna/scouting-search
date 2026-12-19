"""Run by Alembic. migrate() supplies the connection and commits."""

from alembic import context

context.configure(connection=context.config.attributes["connection"])
context.run_migrations()
