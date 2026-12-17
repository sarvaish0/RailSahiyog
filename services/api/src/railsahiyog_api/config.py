"""Runtime settings, read from environment variables prefixed RAILSAHIYOG_.

Secrets (seat provider API keys) go in an untracked `.env` file next to where
the API runs (services/api/.env locally, deploy/.env on the server). Both are
ignored by git; never commit a key.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAILSAHIYOG_", env_file=".env")

    environment: str = "development"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = ["http://localhost:5173"]

    # Built by `python -m railsahiyog_api.timetable.build` (see data/README.md).
    # The default fits running from services/api.
    timetable_path: Path = Path("../../data/build/timetable.json.gz")
    # Stage 2: up to 4 changes (DECISIONS.md R4-Q6); default 1, wait 6 h.
    max_changes_allowed: int = 4
    default_max_changes: int = 1
    default_max_wait_minutes: int = 360

    # --- Seat checks (DECISIONS.md R2-Q3, R3-Q3; RESEARCH.md 9.6) ---------
    # mock needs no key and gives sample data, labelled as such.
    seat_provider: Literal["mock", "indianrailapi", "railradar"] = "mock"
    # Used when the primary fails or its budget is spent; needs its own key.
    seat_fallback: Literal["none", "railradar"] = "railradar"
    # memory is fine for one API worker; the server uses redis.
    seat_store: Literal["memory", "redis"] = "memory"

    indianrailapi_key: SecretStr | None = None
    indianrailapi_base_url: str = "https://indianrailapi.com"
    indianrailapi_daily_limit: int = 500  # Standard plan
    railradar_key: SecretStr | None = None
    railradar_base_url: str = "https://api.railradar.in"
    railradar_monthly_limit: int = 500  # Free plan
    mock_daily_limit: int = 500
    mock_latency_ms: int = 300

    seat_default_class: str = "3A"
    seat_auto_cards: int = 3
    seat_low_remaining: int = 50
    seat_max_calls_per_search: int = 15
    seat_concurrency: int = 4
    seat_retries: int = 2
    seat_timeout_seconds: float = 10.0
    seat_booking_window_days: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
