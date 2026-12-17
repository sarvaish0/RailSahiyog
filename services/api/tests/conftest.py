from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from railsahiyog_api.config import Settings
from railsahiyog_api.main import create_app
from railsahiyog_api.search import JourneySearch
from railsahiyog_api.timetable.build import build
from railsahiyog_api.timetable.gtfs import read_feed

FIXTURE_GTFS = Path(__file__).parent / "fixtures" / "gtfs"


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


@pytest.fixture
def client(mini_search: JourneySearch, tmp_path: Path) -> TestClient:
    settings = Settings(timetable_path=tmp_path / "missing.json.gz")
    return TestClient(create_app(settings, search=mini_search))
