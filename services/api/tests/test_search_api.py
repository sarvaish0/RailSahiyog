from typing import Any

from fastapi.testclient import TestClient

from railsahiyog_api.config import Settings
from railsahiyog_api.main import create_app

# 2027-01-05 is a Tuesday.
TUESDAY = "2027-01-05"


def search(client: TestClient, **params: Any) -> Any:
    response = client.get("/search", params={"date": TUESDAY, **params})
    assert response.status_code == 200, response.text
    return response.json()


def trains(body: Any) -> list[str]:
    return ["+".join(leg["train"] for leg in j["legs"]) for j in body["journeys"]]


def test_direct_journey_with_times_in_ist(client: TestClient) -> None:
    body = search(client, **{"from": "A", "to": "B"})
    # The cargo (07:00) and suburban local (07:30) trains are not offered.
    assert trains(body) == ["12001"]
    leg = body["journeys"][0]["legs"][0]
    assert leg["departure"] == "2027-01-05T08:00:00+05:30"
    assert leg["arrival"] == "2027-01-05T12:00:00+05:30"
    assert leg["board"] == {"code": "A", "name": "ALPHA JN"}
    assert leg["unreserved"] is False
    assert body["origin"]["kind"] == "station"
    assert body["attribution"].endswith("Test Publisher")


def test_one_change_to_a_city(client: TestClient) -> None:
    body = search(client, **{"from": "A", "to": "Testville"})
    assert body["destination"]["name"] == "Testpur"
    assert trains(body) == ["12003+12005"]
    change = body["journeys"][0]["change_points"][0]["recommended"]
    assert change["alight_at"]["code"] == "X"
    assert change["wait_minutes"] == 30
    assert change["cross_station"] is False
    assert change["tight"] is False


def test_leave_after_time(client: TestClient) -> None:
    assert trains(search(client, **{"from": "A", "to": "X"})) == ["12003", "12001"]
    assert trains(search(client, **{"from": "A", "to": "X", "depart_after": "07:00"})) == ["12001"]


def test_weekday_only_train_crossing_midnight(client: TestClient) -> None:
    body = search(client, **{"from": "Testpur", "to": "B"})
    assert trains(body) == ["12007"]
    assert body["journeys"][0]["arrival"] == "2027-01-06T01:30:00+05:30"
    wednesday = client.get("/search", params={"from": "Testpur", "to": "B", "date": "2027-01-06"})
    assert wednesday.json()["journeys"] == []


def test_unknown_place_is_404(client: TestClient) -> None:
    r = client.get("/search", params={"from": "Nowhere", "to": "B", "date": TUESDAY})
    assert r.status_code == 404
    assert "Nowhere" in r.json()["detail"]


def test_same_place_is_422(client: TestClient) -> None:
    r = client.get("/search", params={"from": "C1", "to": "Testpur", "date": TUESDAY})
    assert r.status_code == 422


def test_date_outside_timetable_is_422(client: TestClient) -> None:
    r = client.get("/search", params={"from": "A", "to": "B", "date": "2030-01-01"})
    assert r.status_code == 422
    assert "2027-01-01 to 2027-12-31" in r.json()["detail"]


def test_more_than_four_changes_is_422(client: TestClient) -> None:
    r = client.get("/search", params={"from": "A", "to": "B", "date": TUESDAY, "max_changes": 5})
    assert r.status_code == 422
    r = client.get("/search", params={"from": "A", "to": "B", "date": TUESDAY, "max_changes": 4})
    assert r.status_code == 200


def test_wait_limits(client: TestClient) -> None:
    for bad in (-1, 1441):
        r = client.get(
            "/search",
            params={"from": "A", "to": "B", "date": TUESDAY, "max_wait_minutes": bad},
        )
        assert r.status_code == 422
    # A 20 minute cap rules out the 30 minute change at X.
    body = search(client, **{"from": "A", "to": "Testpur", "max_wait_minutes": 20})
    assert body["journeys"] == []


def test_no_timetable_is_503(tmp_path: Any) -> None:
    settings = Settings(timetable_path=tmp_path / "missing.json.gz")
    with TestClient(create_app(settings)) as client:
        r = client.get("/search", params={"from": "A", "to": "B", "date": TUESDAY})
        assert r.status_code == 503
