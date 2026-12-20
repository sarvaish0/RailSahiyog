"""Seat service setup from settings, and the Redis store."""

import os
import socket
from pathlib import Path

import pytest

from railsahiyog_api.config import Settings
from railsahiyog_api.search import diversify
from railsahiyog_api.seats.setup import SeatSetupError, make_slots
from railsahiyog_api.seats.store import MemoryStore, RedisStore


def names(settings: Settings) -> list[str]:
    return [s.provider.name for s in make_slots(settings, MemoryStore())]


def test_mock_by_default_and_when_a_key_is_missing(tmp_path: Path) -> None:
    assert names(Settings(_env_file=None)) == ["mock"]
    assert names(Settings(_env_file=None, seat_provider="indianrailapi")) == ["mock"]


def test_missing_key_is_an_error_in_production() -> None:
    with pytest.raises(SeatSetupError, match="RAILSAHIYOG_INDIANRAILAPI_KEY"):
        make_slots(
            Settings(_env_file=None, seat_provider="indianrailapi", environment="production"),
            MemoryStore(),
        )


def test_primary_then_fallback() -> None:
    both = Settings(
        _env_file=None,
        seat_provider="indianrailapi",
        indianrailapi_key="a",
        railradar_key="b",
    )
    slots = make_slots(both, MemoryStore())
    assert [s.provider.name for s in slots] == ["indianrailapi", "railradar"]
    assert (slots[0].budget.limit, slots[0].budget.period) == (500, "day")
    assert not slots[0].fallback and slots[1].fallback
    # RailRadar: 400 of the plan's 500 a month, 100 kept back, 20 a day.
    assert (slots[1].budget.limit, slots[1].budget.period) == (400, "month")
    assert slots[1].budget.reserve == 100
    assert slots[1].daily is not None
    assert (slots[1].daily.limit, slots[1].daily.period) == (20, "day")
    no_fallback = both.model_copy(update={"seat_fallback": "none"})
    assert names(no_fallback) == ["indianrailapi"]
    only_primary = both.model_copy(update={"railradar_key": None})
    assert names(only_primary) == ["indianrailapi"]


def test_keys_never_appear_in_settings_repr() -> None:
    s = Settings(_env_file=None, indianrailapi_key="sk_live_secret")
    assert "sk_live_secret" not in repr(s)


def test_diversify_keeps_the_fastest_fewest_and_shortest_wait_in_view() -> None:
    def card(i: int, duration: int, legs: int, wait: int) -> dict[str, object]:
        return {"id": i, "duration": duration, "arrival": i, "legs": [0] * legs, "total_wait": wait}

    cards = [card(i, 600, 3, 100) for i in range(5)]
    cards += [card(5, 300, 3, 100), card(6, 700, 1, 100), card(7, 700, 3, 5), card(8, 700, 3, 90)]
    top = [c["id"] for c in diversify(cards, 4)]
    assert top[:4] == [0, 5, 6, 7]
    assert sorted(top) == list(range(9))
    assert diversify(cards[:3], 4) == cards[:3]


def _redis_url() -> str | None:
    url = os.environ.get("RAILSAHIYOG_TEST_REDIS_URL", "redis://localhost:6379/15")
    try:
        socket.create_connection(("localhost", 6379), timeout=0.2).close()
    except OSError:
        return None
    return url


async def test_redis_store() -> None:
    url = _redis_url()
    if url is None:
        pytest.skip("no Redis on localhost:6379")
    store = RedisStore(url)
    try:
        await store.set("t:key", "v", 60)
        assert await store.get("t:key") == "v"
        await store._redis.delete("t:n")
        assert await store.incr("t:n", 2, 60) == 2
        assert await store.incr("t:n", -1, 60) == 1
        assert await store._redis.ttl("t:n") > 0
        assert await store.get("t:none") is None
    finally:
        await store._redis.delete("t:key", "t:n")
        await store.aclose()


async def test_file_store_keeps_the_count_across_restarts(tmp_path: Path) -> None:
    from railsahiyog_api.seats.store import FileStore

    path = tmp_path / "store.json"
    clock = [1000.0]
    store = FileStore(path, clock=lambda: clock[0])
    assert await store.incr("budget", 3, 60) == 3
    await store.set("short", "x", 5)
    clock[0] += 10
    again = FileStore(path, clock=lambda: clock[0])
    assert await again.incr("budget", 1, 60) == 4
    assert await again.get("short") is None
    clock[0] += 100
    assert await FileStore(path, clock=lambda: clock[0]).get("budget") is None
