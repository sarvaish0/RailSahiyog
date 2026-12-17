"""Loads the timetable build and the search engine for the golden routes.

The build is not committed (data/README.md). Without it these tests skip,
unless RAILSAHIYOG_REQUIRE_TIMETABLE=1 (set in CI), where they fail instead.
"""

import gzip
import json
import os
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BUILD = REPO_ROOT / "data" / "build" / "timetable.json.gz"


def _missing(reason: str) -> None:
    if os.environ.get("RAILSAHIYOG_REQUIRE_TIMETABLE") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.fixture(scope="session")
def timetable_build() -> dict[str, Any]:
    path = Path(os.environ.get("RAILSAHIYOG_TIMETABLE_PATH", DEFAULT_BUILD))
    if not path.is_file():
        _missing(f"no timetable build at {path}; see data/README.md")
    with gzip.open(path, "rb") as f:
        build: dict[str, Any] = json.loads(f.read())
    return build


@pytest.fixture(scope="session")
def engine(timetable_build: dict[str, Any]) -> Any:
    try:
        from railsahiyog_api.search import JourneySearch
    except ImportError as e:  # API or search core not installed
        _missing(f"search engine not installed: {e}")
    return JourneySearch(timetable_build)
