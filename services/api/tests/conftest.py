from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from railsahiyog_api.config import Settings
from railsahiyog_api.main import create_app
from railsahiyog_api.search import JourneySearch
from railsahiyog_api.seats.budget import IST, Budget
from railsahiyog_api.seats.providers import MockProvider
from railsahiyog_api.seats.service import ProviderSlot, SeatConfig, SeatService
from railsahiyog_api.seats.store import MemoryStore
from railsahiyog_api.timetable.build import build
from railsahiyog_api.timetable.gtfs import read_feed

FIXTURE_GTFS = Path(__file__).parent / "fixtures" / "gtfs"

# Tests never read services/api/.env: it may hold real provider keys, and a
# test must never spend a request (RailRadar allows 500 a month).
Settings.model_config["env_file"] = None


@pytest.fixture(autouse=True)
def _no_real_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("RAILSAHIYOG_INDIANRAILAPI_KEY", "RAILSAHIYOG_RAILRADAR_KEY"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture(scope="session")
def data_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("data")
    (d / "cities.csv").write_text(
        "city,aliases,stations,source\nTestpur,Testville,C1|C2,test\n", encoding="utf-8"
    )
    (d / "transfers.csv").write_text("from,to,minutes,source,checked_by\n", encoding="utf-8")
    (d / "train_overrides.csv").write_text("train,category,source,note\n", encoding="utf-8")
    return d


@pytest.fixture(scope="session")
def mini_build(data_dir: Path) -> dict[str, object]:
    return build(read_feed(FIXTURE_GTFS), data_dir)


@pytest.fixture(scope="session")
def mini_search(mini_build: dict[str, object]) -> JourneySearch:
    return JourneySearch(mini_build)


# The tests' "today": 17 Dec 2026, 10:00 IST. Fixture trains run in 2027.
NOW = datetime(2026, 12, 17, 10, 0, tzinfo=IST)


def make_seats(
    provider: Any = None, limit: int = 500, config: SeatConfig | None = None
) -> SeatService:
    store = MemoryStore()
    provider = provider or MockProvider()
    budget = Budget(store, provider.name, limit, now=lambda: NOW)
    return SeatService(
        [ProviderSlot(provider, budget)],
        store,
        config or SeatConfig(retry_base_seconds=0),
        now=lambda: NOW,
    )


@pytest.fixture
def seats() -> SeatService:
    return make_seats()


@pytest.fixture
def client(mini_search: JourneySearch, seats: SeatService, tmp_path: Path) -> TestClient:
    settings = Settings(timetable_path=tmp_path / "missing.json.gz")
    return TestClient(create_app(settings, search=mini_search, seats=seats))
