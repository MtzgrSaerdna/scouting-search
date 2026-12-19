from decimal import Decimal
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ENV_FILE = Path("../.env")
"""Relative to backend/, where the commands of the README run. Does not exist in the container."""


class Settings(BaseSettings):
    """Configuration, read from environment variables of the same name.

    Locally, what is missing there is taken from the .env file of the repository.
    """

    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ENV_FILE, env_ignore_empty=True, extra="ignore"
    )

    database_url: str
    app_version: str = "development"

    claude_api_key: SecretStr | None = None
    """Not called ANTHROPIC_API_KEY, so that a key meant for something else is never used."""
    claude_model: str = "claude-opus-5-5"
    daily_budget_eur: Decimal = Decimal(1)
    """For searching. The commands that ask the language model have a limit for each run instead."""

    embedding_model_directory: Path = Path.home() / ".cache/scouting-search/embedding-model"
