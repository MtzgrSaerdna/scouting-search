from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configuration, read from environment variables of the same name."""

    database_url: str
    app_version: str = "development"
