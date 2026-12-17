"""Golden route runner. Validates case files now; compares engine results from stage 1."""

import json
from pathlib import Path
from typing import Any

import pytest

CASES_DIR = Path(__file__).parent / "cases"
ALLOWED_TAGS = {"midnight", "multi-day", "weekday-only", "cross-station", "max-wait", "direct"}
TEMPLATE = CASES_DIR / "_example.json"


def load_cases() -> list[Path]:
    return sorted(p for p in CASES_DIR.glob("*.json") if not p.name.startswith("_"))


def check_case(case: dict[str, Any]) -> None:
    for key in ("id", "description", "tags", "timetable_version", "query", "expect"):
        assert key in case, f"missing field {key!r}"
    assert set(case["tags"]) <= ALLOWED_TAGS, f"unknown tags {set(case['tags']) - ALLOWED_TAGS}"
    query = case["query"]
    for key in ("from", "to", "date"):
        assert key in query, f"query missing {key!r}"
    assert 0 <= query.get("max_changes", 1) <= 4
    assert 0 <= query.get("max_wait_minutes", 360) <= 24 * 60
    for group in ("must_include", "must_exclude"):
        for journey in case["expect"].get(group, []):
            assert journey, f"empty journey in {group}"
            for leg in journey:
                assert {"train", "board", "alight"} <= leg.keys(), f"bad leg {leg}"


def test_template_is_valid() -> None:
    check_case(json.loads(TEMPLATE.read_text(encoding="utf-8")))


@pytest.mark.parametrize("path", load_cases(), ids=lambda p: p.stem)
def test_case_file_is_valid(path: Path) -> None:
    case = json.loads(path.read_text(encoding="utf-8"))
    check_case(case)
    assert case["id"] == path.stem, "case id must match its file name"


def test_case_ids_are_unique() -> None:
    ids = [json.loads(p.read_text(encoding="utf-8"))["id"] for p in load_cases()]
    assert len(ids) == len(set(ids))
