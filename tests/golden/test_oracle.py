"""Compares the search core with a brute-force reference on random queries.

The two must return the same Pareto set of (departure, arrival, changes):
against Oracle for direct and one-change journeys, and against MultiOracle
for two to four changes. See oracle.py.
"""

import random
from datetime import date, datetime, time
from typing import Any

import pytest
from oracle import MultiOracle, Oracle

DATES = [date(2027, 1, 15), date(2027, 1, 18)]
PAIRS = 25


@pytest.fixture(scope="module")
def oracle(timetable_build: dict[str, Any]) -> Oracle:
    return Oracle(timetable_build)


def queries(oracle: Oracle, cities: dict[str, list[str]]) -> list[tuple[str, str, date, int]]:
    rng = random.Random(20261217)
    busy = sorted(oracle.calls, key=lambda s: -len(oracle.calls[s]))[:300]
    pairs = [tuple(oracle.codes[i] for i in rng.sample(busy, 2)) for _ in range(PAIRS)]
    pairs += [("Mumbai", "Delhi"), ("Kolkata", "Chennai"), ("Pune", "Patna")]
    return [
        (a, b, d, wait)
        for (a, b) in pairs
        for d, wait in zip(DATES, (360, 24 * 60), strict=True)
        if not (a in cities and b in cities and set(cities[a]) & set(cities[b]))
    ]


def minutes(t: datetime, midnight: datetime) -> int:
    return int((t - midnight).total_seconds()) // 60


def test_engine_matches_brute_force(
    engine: Any, oracle: Oracle, timetable_build: dict[str, Any]
) -> None:
    from railsahiyog_api.search import IST, Params
    from railsahiyog_api.timetable.build import day_number

    cities = {c["name"]: c["stations"] for c in timetable_build["cities"]}
    mismatches = []
    for origin, destination, day, wait in queries(oracle, cities):
        result = engine.search(
            Params(origin, destination, day, max_wait_minutes=wait, limit=10_000)
        )
        midnight = datetime.combine(day, time(0), IST)
        got = {
            (minutes(j.departure, midnight), minutes(j.arrival, midnight), j.changes)
            for j in result.journeys
        }
        want = oracle.search(
            cities.get(origin, [origin]),
            cities.get(destination, [destination]),
            day_number(day),
            max_wait=wait,
        )
        if got != want:
            mismatches.append((origin, destination, day, wait, got ^ want))
    assert not mismatches, mismatches


MULTI_PAIRS = 8


def test_engine_matches_brute_force_with_more_changes(
    engine: Any, timetable_build: dict[str, Any]
) -> None:
    """Two to four changes, against MultiOracle (memoised recursion, no
    earliest-arrival pruning). Fewer pairs, since the oracle is slow."""
    from railsahiyog_api.search import IST, Params
    from railsahiyog_api.timetable.build import day_number

    oracle = MultiOracle(timetable_build)
    rng = random.Random(20261218)
    busy = sorted(oracle.calls, key=lambda s: -len(oracle.calls[s]))[:300]
    pairs = [tuple(oracle.codes[i] for i in rng.sample(busy, 2)) for _ in range(MULTI_PAIRS)]
    settings = [(2, 360), (3, 720), (4, 360)]
    mismatches = []
    for i, (origin, destination) in enumerate(pairs):
        changes, wait = settings[i % len(settings)]
        day = DATES[i % len(DATES)]
        result = engine.search(
            Params(
                origin,
                destination,
                day,
                max_changes=changes,
                max_wait_minutes=wait,
                limit=10_000,
            )
        )
        midnight = datetime.combine(day, time(0), IST)
        got = {
            (minutes(j.departure, midnight), minutes(j.arrival, midnight), j.changes)
            for j in result.journeys
        }
        want = oracle.search(
            [origin], [destination], day_number(day), max_changes=changes, max_wait=wait
        )
        if got != want:
            mismatches.append((origin, destination, day, changes, wait, got ^ want))
    assert not mismatches, mismatches
