"""Golden route runner (DECISIONS.md R3-Q9).

Checks every case file is well formed, then runs each query through the API's
search engine and compares the journeys with `expect`.
"""

import json
from datetime import date, time
from pathlib import Path
from typing import Any

import pytest

CASES_DIR = Path(__file__).parent / "cases"
ALLOWED_TAGS = {
    "midnight",
    "multi-day",
    "weekday-only",
    "cross-station",
    "max-wait",
    "direct",
    "one-change",
    "city",
    "filtered",
    "multi-change",
    "tight",
}
TEMPLATE = CASES_DIR / "_example.json"

Journey = tuple[tuple[str, str, str], ...]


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
    assert isinstance(case["expect"].get("empty", False), bool)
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


def card_journeys(card: Any) -> set[Journey]:
    """Every journey a card offers: its recommended changes, and each
    alternative change station with the other changes kept."""
    legs = [(leg.train, leg.board.code, leg.alight.code) for leg in card.legs]
    out = {tuple(legs)}
    for i, point in enumerate(card.change_points):
        for alt in point.alternatives:
            moved = list(legs)
            moved[i] = (moved[i][0], moved[i][1], alt.alight_at.code)
            moved[i + 1] = (moved[i + 1][0], alt.board_at.code, moved[i + 1][2])
            out.add(tuple(moved))
    return out


def as_journey(legs: list[dict[str, str]]) -> Journey:
    return tuple((leg["train"], leg["board"], leg["alight"]) for leg in legs)


@pytest.mark.parametrize("path", load_cases(), ids=lambda p: p.stem)
def test_case_against_engine(path: Path, engine: Any, timetable_build: dict[str, Any]) -> None:
    from railsahiyog_api.search import Params

    case = json.loads(path.read_text(encoding="utf-8"))
    if case["timetable_version"] != timetable_build["feed_version"]:
        pytest.fail(
            f"case was checked against feed {case['timetable_version']}, "
            f"build is {timetable_build['feed_version']}; re-check the case"
        )
    q = case["query"]
    result = engine.search(
        Params(
            origin=q["from"],
            destination=q["to"],
            date=date.fromisoformat(q["date"]),
            depart_after=time.fromisoformat(q["depart_after"]) if "depart_after" in q else None,
            depart_before=time.fromisoformat(q["depart_before"]) if "depart_before" in q else None,
            max_changes=q.get("max_changes", 1),
            max_wait_minutes=q.get("max_wait_minutes", 360),
            limit=10_000,
        )
    )
    offered: set[Journey] = set()
    for card in result.journeys:
        offered |= card_journeys(card)
    for legs in case["expect"].get("must_include", []):
        assert as_journey(legs) in offered, f"missing {as_journey(legs)}; got {sorted(offered)}"
    for legs in case["expect"].get("must_exclude", []):
        assert as_journey(legs) not in offered, f"should not offer {as_journey(legs)}"
    if case["expect"].get("empty"):
        assert not offered, f"expected no journeys; got {sorted(offered)}"
