"""Seat fields on /search, and the Server-Sent Event streams."""

import json
from pathlib import Path
from typing import Any

from conftest import make_seats
from fastapi.testclient import TestClient

from railsahiyog_api.config import Settings
from railsahiyog_api.main import create_app
from railsahiyog_api.search import JourneySearch

TUESDAY = "2027-01-05"


def events(text: str) -> list[tuple[str, Any]]:
    out = []
    for block in text.strip().split("\n\n"):
        name, data = "message", None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
        if data is not None:
            out.append((name, data))
    return out


def stream(client: TestClient, path: str, **params: Any) -> list[tuple[str, Any]]:
    with client.stream("GET", path, params=params) as r:
        assert r.status_code == 200, r.read()
        assert r.headers["content-type"].startswith("text/event-stream")
        return events(r.read().decode())


def test_search_marks_seat_check_mode_and_keys(client: TestClient) -> None:
    body = client.get("/search", params={"from": "A", "to": "X", "date": TUESDAY}).json()
    assert body["seats"] == {
        "provider": "mock",
        "sample_data": True,
        "preferred_class": "3A",
        "auto_checks": True,
    }
    assert [j["seat_check"] for j in body["journeys"]] == ["auto", "auto"]
    leg = body["journeys"][0]["legs"][0]
    assert leg["seat_key"] == f"{leg['train']}-A-X-20270105"
    assert leg["booking"] == "open"


def test_search_stream_sends_journeys_then_seats_then_done(client: TestClient) -> None:
    got = stream(client, "/search/stream", **{"from": "A", "to": "Testpur", "date": TUESDAY})
    names = [name for name, _ in got]
    assert names[0] == "journeys" and names[-1] == "done"
    journeys = got[0][1]["journeys"]
    keys = {leg["seat_key"] for j in journeys for leg in j["legs"]}
    seats = [data for name, data in got if name == "seat"]
    assert {s["leg"] for s in seats} == keys
    assert all(s["status"] == "checked" and s["provider"] == "mock" for s in seats)
    assert got[-1][1]["legs"] == len(keys)


def test_only_top_cards_are_auto(mini_search: JourneySearch, tmp_path: Path) -> None:
    settings = Settings(timetable_path=tmp_path / "none", seat_auto_cards=1)
    client = TestClient(create_app(settings, search=mini_search, seats=make_seats()))
    got = stream(client, "/search/stream", **{"from": "A", "to": "X", "date": TUESDAY})
    journeys = got[0][1]["journeys"]
    assert [j["seat_check"] for j in journeys] == ["auto", "button"]
    seat_legs = {d["leg"] for n, d in got if n == "seat"}
    assert seat_legs == {journeys[0]["legs"][0]["seat_key"]}


def test_low_budget_turns_every_card_to_the_button(
    mini_search: JourneySearch, tmp_path: Path
) -> None:
    settings = Settings(timetable_path=tmp_path / "none")
    client = TestClient(create_app(settings, search=mini_search, seats=make_seats(limit=40)))
    got = stream(client, "/search/stream", **{"from": "A", "to": "X", "date": TUESDAY})
    assert got[0][1]["seats"]["auto_checks"] is False
    assert {j["seat_check"] for j in got[0][1]["journeys"]} == {"button"}
    assert [n for n, _ in got] == ["journeys", "done"]
    # The button still works while any budget is left.
    key = got[0][1]["journeys"][0]["legs"][0]["seat_key"]
    button = stream(client, "/seats/stream", leg=key)
    assert button[0][0] == "seat" and button[0][1]["status"] == "checked"


def test_beyond_booking_window_needs_no_check(client: TestClient) -> None:
    # 23 Feb 2027 is a Tuesday, 68 days after "today" (17 Dec 2026).
    got = stream(client, "/search/stream", **{"from": "A", "to": "B", "date": "2027-02-23"})
    card = got[0][1]["journeys"][0]
    assert card["seat_check"] == "none"
    assert card["legs"][0]["booking"] == "not_open_yet"
    assert card["legs"][0]["booking_opens_on"] == "2026-12-25"
    assert [n for n, _ in got] == ["journeys", "done"]


def test_preferred_class(client: TestClient) -> None:
    got = stream(
        client, "/search/stream", **{"from": "A", "to": "B", "date": TUESDAY, "class": "SL"}
    )
    seat = next(d for n, d in got if n == "seat")
    assert seat["preferred_class"] == "SL"
    bad = client.get("/search", params={"from": "A", "to": "B", "date": TUESDAY, "class": "XX"})
    assert bad.status_code == 422


def test_seat_button_checks_leg_keys(client: TestClient) -> None:
    ok = stream(client, "/seats/stream", leg="12001-A-B-20270105", **{"class": "2A"})
    assert ok[0][1]["status"] == "checked" and ok[0][1]["preferred_class"] == "2A"
    assert ok[-1][0] == "done"
    for bad in (
        "12001-B-A-20270105",  # wrong direction
        "12007-C2-B-20270106",  # 12007 runs on Tuesdays only
        "99999-A-B-20270105",  # no such train
        "garbage",
    ):
        r = client.get("/seats/stream", params={"leg": bad})
        assert r.status_code == 422, bad
    many = client.get("/seats/stream", params={"leg": ["12001-A-B-20270105"] * 11})
    assert many.status_code == 422


def test_night_train_leg_key_uses_the_boarding_date(client: TestClient) -> None:
    body = client.get("/search", params={"from": "Testpur", "to": "B", "date": TUESDAY}).json()
    assert body["journeys"][0]["legs"][0]["seat_key"] == "12007-C2-B-20270105"
    got = stream(client, "/seats/stream", leg="12007-C2-B-20270105")
    assert got[0][1]["status"] == "checked"


def test_seat_status(client: TestClient) -> None:
    body = client.get("/seats/status").json()
    assert body["provider"] == "mock" and body["sample_data"] is True
    assert body["providers"][0]["remaining"] == 500
    health = client.get("/health").json()
    assert health["seat_provider"] == "mock"
