"""Runtime settings, read from environment variables prefixed RAILSAHIYOG_."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAILSAHIYOG_", env_file=".env")

    environment: str = "development"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = ["http://localhost:5173"]

    # Built by `python -m railsahiyog_api.timetable.build` (see data/README.md).
    # The default fits running from services/api.
    timetable_path: Path = Path("../../data/build/timetable.json.gz")
    # Stage 1 serves direct and one-change journeys; the engine supports up
    # to 4 (DECISIONS.md R4-Q6 release plan).
    max_changes_allowed: int = 1
    default_max_wait_minutes: int = 360


@lru_cache
def get_settings() -> Settings:
    return Settings()
