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
    # memory forgets the request count on restart; file keeps it (one worker,
    # no Redis needed); the server uses redis.
    seat_store: Literal["memory", "file", "redis"] = "memory"
    seat_store_path: Path = Path(".seat-store.json")

    indianrailapi_key: SecretStr | None = None
    indianrailapi_base_url: str = "https://api.indianrailapi.com"
    indianrailapi_daily_limit: int = 500  # Standard plan
    railradar_key: SecretStr | None = None
    railradar_base_url: str = "https://api.railradar.in"
    # Free plan: 500 a month. RailSahiyog spends at most the monthly limit
    # below and leaves the rest of the plan as a margin, also against
    # RailRadar's own count; plus at most the daily limit on any one IST day.
    railradar_plan_limit: int = 500
    railradar_monthly_limit: int = 400
    railradar_daily_limit: int = 20
    # The fallback answers only the "Check seats" button unless this is on.
    seat_fallback_on_auto: bool = False
    seat_fallback_min_ttl_seconds: int = 6 * 3600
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
    # Cache lifetimes (RESEARCH.md 9.6); raise them when the plan is small.
    seat_ttl_far_seconds: int = 2 * 3600
    seat_ttl_week_seconds: int = 20 * 60
    seat_ttl_tatkal_seconds: int = 3 * 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
