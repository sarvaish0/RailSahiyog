"""Seat-check service: booking window, cache, dedupe, budgets, fallback,
retries and the provider parsers (no network: httpx.MockTransport)."""

import asyncio
import time
from datetime import date, datetime, timedelta
from typing import Any

import httpx
import pytest
from conftest import NOW, make_seats

from railsahiyog_api.seats.budget import IST, Budget
from railsahiyog_api.seats.classes import classes_for, preferred_for
from railsahiyog_api.seats.providers import (
    IndianRailApiProvider,
    MockProvider,
    ProviderAnswer,
    ProviderError,
    ProviderUnavailable,
    QuotaExceeded,
    RailRadarProvider,
)
from railsahiyog_api.seats.service import ProviderSlot, SeatConfig, SeatService
from railsahiyog_api.seats.store import MemoryStore
from railsahiyog_api.seats.types import (
    ClassAvailability,
    LegToCheck,
    SeatRequest,
    classify_status,
    leg_key,
    parse_leg_key,
)


def leg(
    train: str = "12951", days_ahead: int = 10, category: str = "rajdhani", **kw: Any
) -> LegToCheck:
    departure = (NOW + timedelta(days=days_ahead)).replace(hour=17, minute=0)
    key = leg_key(train, kw.get("board", "MMCT"), kw.get("alight", "NDLS"), departure.date())
    return LegToCheck(
        key=key,
        train=train,
        category=category,
        unreserved=kw.get("unreserved", False),
        board=kw.get("board", "MMCT"),
        alight=kw.get("alight", "NDLS"),
        departure=departure,
    )


async def collect(service: SeatService, legs: list[LegToCheck], **kw: Any) -> dict[str, Any]:
    return {r.leg: r async for r in service.stream(legs, "3A", **kw)}


class Scripted:
    """A provider that answers from a script, counting calls."""

    def __init__(self, *outcomes: Any, name: str = "scripted", delay: float = 0) -> None:
        self.outcomes = list(outcomes)
        self.name = name
        self.all_classes = False
        self.authoritative = True
        self.calls = 0
        self.delay = delay

    async def check(self, req: SeatRequest) -> ProviderAnswer:
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return ProviderAnswer(
            [
                ClassAvailability(
                    class_code=req.classes[0], status=outcome, kind=classify_status(outcome)[0]
                )
            ]
        )

    async def aclose(self) -> None:
        return None


def service_with(
    *providers: Any, limits: tuple[int, ...] = (500, 500), **config: Any
) -> SeatService:
    store = MemoryStore()
    slots = [
        ProviderSlot(p, Budget(store, p.name, limit, now=lambda: NOW))
        for p, limit in zip(providers, limits, strict=False)
    ]
    return SeatService(slots, store, SeatConfig(retry_base_seconds=0, **config), now=lambda: NOW)


@pytest.mark.parametrize(
    ("text", "kind", "count"),
    [
        ("AVAILABLE-0045", "available", 45),
        ("AVBL 7", "available", 7),
        ("CURR_AVBL-0012", "available", 12),
        ("RAC 12", "rac", 12),
        ("RAC12/RAC5", "rac", 5),
        ("GNWL23/WL10", "waitlist", 10),
        ("PQWL 4", "waitlist", 4),
        ("REGRET/WL", "regret", None),
        ("NOT AVAILABLE", "not_available", None),
        ("Class Not Exist", "not_available", None),
        ("TRAIN DEPARTED", "not_available", None),
        ("", "unknown", None),
        ("???", "unknown", None),
    ],
)
def test_classify_status(text: str, kind: str, count: int | None) -> None:
    assert classify_status(text) == (kind, count)


def test_leg_keys_round_trip() -> None:
    key = leg_key("12951", "MMCT", "NDLS", date(2027, 1, 20))
    assert key == "12951-MMCT-NDLS-20270120"
    assert parse_leg_key(key) == ("12951", "MMCT", "NDLS", date(2027, 1, 20))
    for bad in ("12951-MMCT-NDLS-20271320", "x", "12951-mmct-NDLS-20270120", "1-A-B-2027012"):
        assert parse_leg_key(bad) is None


def test_classes_by_category() -> None:
    assert preferred_for("shatabdi", "3A") == "CC"
    assert preferred_for("shatabdi", "1A") == "EC"
    assert preferred_for("rajdhani", "SL") == "3A"
    assert preferred_for("mail_express", "SL") == "SL"
    assert "SL" in classes_for("mail_express")


def test_booking_window_is_60_days_excluding_the_journey_date() -> None:
    service = make_seats()

    def at(d):
        return datetime.combine(
            NOW.date() + timedelta(days=d), datetime.min.time(), IST
        ) + timedelta(hours=9)  # noqa: E731

    assert service.booking(at(60), False) == ("open", None)
    assert service.booking(at(61), False) == ("not_open_yet", NOW.date() + timedelta(days=1))
    assert service.booking(NOW - timedelta(minutes=1), False) == ("departed", None)
    assert service.booking(at(5), True) == ("unreserved", None)


async def test_quick_answers_spend_nothing() -> None:
    provider = MockProvider()
    service = make_seats(provider)
    legs = [
        leg(days_ahead=90),
        leg("56001", unreserved=True, category="passenger"),
        leg(days_ahead=-1),
    ]
    results = await collect(service, legs)
    assert [r.status for r in results.values()] == ["not_open_yet", "unreserved", "departed"]
    assert results[legs[0].key].booking_opens_on == legs[0].departure.date() - timedelta(days=60)
    assert provider.calls == 0
    assert await service.primary.budget.used() == 0


async def test_mock_answers_all_classes_and_marks_sample_data() -> None:
    service = make_seats()
    result = (await collect(service, [leg()]))[leg().key]
    assert result.status == "checked"
    assert result.provider == "mock"
    assert [c.class_code for c in result.classes] == list(classes_for("rajdhani"))
    assert result.has_seats is not None
    assert (await service.status())["sample_data"] is True


async def test_dedupe_cache_and_single_flight() -> None:
    provider = Scripted("AVAILABLE-0010", delay=0.01)
    service = service_with(provider)
    a = leg()
    # The same leg twice in one stream: one call.
    results = await collect(service, [a, a])
    assert len(results) == 1 and provider.calls == 1
    # Served from the cache next time.
    again = await collect(service, [a])
    assert again[a.key].cached is True and provider.calls == 1
    # Two streams asking at once for a new leg: still one upstream call.
    b = leg(days_ahead=12)
    r1, r2 = await asyncio.gather(collect(service, [b]), collect(service, [b]))
    assert r1[b.key].status == r2[b.key].status == "checked"
    assert provider.calls == 2


async def test_cache_lifetime_shrinks_near_the_journey() -> None:
    service = make_seats()
    assert service._ttl(NOW.date() + timedelta(days=30)) == 2 * 3600
    assert service._ttl(NOW.date() + timedelta(days=5)) == 20 * 60
    assert service._ttl(NOW.date() + timedelta(days=1)) == 3 * 60


async def test_per_search_cap_leaves_the_rest_to_the_button() -> None:
    provider = Scripted("AVAILABLE-0010")
    service = service_with(provider, concurrency=1)
    legs = [leg(days_ahead=d) for d in (3, 4, 5)]
    results = await collect(service, legs, max_calls=2)
    statuses = sorted(r.status for r in results.values())
    assert statuses == ["checked", "checked", "not_checked"]
    assert provider.calls == 2
    # The button has no per-search cap.
    skipped = next(r for r in results.values() if r.status == "not_checked")
    target = next(x for x in legs if x.key == skipped.leg)
    assert (await service.check(target, "3A")).status == "checked"


async def test_retries_then_fallback_to_second_provider() -> None:
    flaky = Scripted(ProviderError("boom", retryable=True), name="primary")
    backup = Scripted("RAC 3", name="backup")
    backup.authoritative = False
    service = service_with(flaky, backup, retries=2)
    result = (await collect(service, [leg()]))[leg().key]
    assert flaky.calls == 3  # first try and two retries
    assert result.provider == "backup" and result.authoritative is False
    assert result.classes[0].kind == "rac"
    # Every attempt counts against the budget.
    assert await service.slots[0].budget.used() == 3


async def test_quota_exceeded_exhausts_the_budget_and_falls_back() -> None:
    primary = Scripted(QuotaExceeded("limit reached"), name="primary")
    backup = Scripted("AVAILABLE-0001", name="backup")
    service = service_with(primary, backup)
    result = (await collect(service, [leg()]))[leg().key]
    assert result.provider == "backup"
    assert await service.slots[0].budget.remaining() == 0
    assert await service.auto_allowed() is False
    # The primary is not asked again today.
    await collect(service, [leg(days_ahead=20)])
    assert primary.calls == 1


async def test_budget_exhausted_when_no_provider_has_requests_left() -> None:
    provider = Scripted("AVAILABLE-0001")
    service = service_with(provider, limits=(1,))
    results = await collect(service, [leg(days_ahead=3), leg(days_ahead=4)])
    assert sorted(r.status for r in results.values()) == ["budget_exhausted", "checked"]
    assert provider.calls == 1


async def test_auto_checks_stop_when_budget_runs_low() -> None:
    service = make_seats(limit=60)  # low_remaining defaults to 50
    assert await service.auto_allowed() is True
    await service.primary.budget.take(10)
    assert await service.auto_allowed() is False


async def test_budget_resets_each_day_and_follows_provider_count() -> None:
    store = MemoryStore()
    today = [NOW]
    budget = Budget(store, "p", 500, now=lambda: today[0])
    assert await budget.take(3)
    await budget.observe_remaining(400)
    assert await budget.remaining() == 400
    await budget.observe_remaining(450)  # never raises the count back
    assert await budget.remaining() == 400
    today[0] = NOW + timedelta(days=1)
    assert await budget.remaining() == 500


async def test_errors_are_not_cached() -> None:
    provider = Scripted(ProviderError("bad answer"), "AVAILABLE-0003")
    service = service_with(provider, retries=0)
    first = (await collect(service, [leg()]))[leg().key]
    assert first.status == "error"
    second = (await collect(service, [leg()]))[leg().key]
    assert second.status == "checked" and second.cached is False


# --- provider parsers, against canned HTTP answers ----------------------------

KEY = "sk_test_123"


def transport(handler: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def request(cls: str = "3A") -> SeatRequest:
    return SeatRequest("12951", "MMCT", "NDLS", date(2027, 1, 20), (cls,))


async def test_indianrailapi_url_and_parsing() -> None:
    seen: list[str] = []

    def handler(r: httpx.Request) -> httpx.Response:
        seen.append(str(r.url))
        return httpx.Response(
            200,
            json={
                "ResponseCode": "200",
                "TrainNumber": "12951",
                "Availability": [
                    {"JourneyDate": "19-01-2027", "Availability": "GNWL 5/WL 2"},
                    {"JourneyDate": "20-01-2027", "Availability": "AVAILABLE-0045"},
                ],
                "Message": "SUCCESS",
            },
            headers={"X-RateLimit-Remaining": "321"},
        )

    p = IndianRailApiProvider(KEY, client=transport(handler))
    answer = await p.check(request())
    assert seen == [
        "https://api.indianrailapi.com/api/v2/SeatAvailability/apikey/sk_test_123/TrainNumber/12951"
        "/From/MMCT/To/NDLS/Date/20270120/Quota/GN/Class/3A"
    ]
    assert answer.classes[0].kind == "available" and answer.classes[0].count == 45
    assert answer.remaining == 321


@pytest.mark.parametrize(
    ("body", "status", "error"),
    [
        ({"ResponseCode": "210", "Message": "Daily limit exceeded"}, 200, QuotaExceeded),
        ({"ResponseCode": "204", "Message": "Invalid train"}, 200, ProviderError),
        ({"ResponseCode": "200", "Message": "SUCCESS"}, 200, ProviderError),
        ({}, 429, QuotaExceeded),
        ({}, 503, ProviderError),
    ],
)
async def test_indianrailapi_errors(body: Any, status: int, error: type[Exception]) -> None:
    p = IndianRailApiProvider(KEY, client=transport(lambda r: httpx.Response(status, json=body)))
    with pytest.raises(error):
        await p.check(request())


async def test_indianrailapi_class_not_on_train() -> None:
    body = {"ResponseCode": "204", "Message": "Class does not exist in this train"}
    p = IndianRailApiProvider(KEY, client=transport(lambda r: httpx.Response(200, json=body)))
    answer = await p.check(request("1A"))
    assert answer.classes[0].kind == "not_available"


async def test_network_errors_never_show_the_key() -> None:
    def handler(r: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"cannot reach {r.url}", request=r)

    p = IndianRailApiProvider(KEY, client=transport(handler))
    with pytest.raises(ProviderError) as e:
        await p.check(request())
    assert KEY not in str(e.value) and e.value.retryable


def railradar_body(*days: dict[str, Any]) -> dict[str, Any]:
    """The documented seat answer (https://railradar.in/docs/seat-availability)."""
    return {
        "success": True,
        "data": {
            "trainNumber": "12951",
            "trainName": "Mumbai Central - New Delhi Rajdhani Express",
            "classCode": "3A",
            "quotaCode": "GN",
            "generatedAt": "2026-12-19T14:02:30+05:30",
            "calendar": list(days),
        },
        "meta": {"traceId": "550e8400", "timestamp": "2026-12-19T14:02:30+05:30"},
    }


AVAILABLE_DAY = {
    "date": "2027-01-20",
    "rawDate": "20-01-2027",
    "status": "AVAILABLE 12",
    "statusCode": "AVAILABLE",
    "isAvailable": True,
    "availableSeats": 12,
}
WAITLIST_DAY = {
    "date": "2027-01-21",
    "rawDate": "21-01-2027",
    "status": "WL 25/WL 12",
    "statusCode": "WAITLIST",
    "isAvailable": False,
    "waitlistNumber": 12,
    "waitlistType": "GNWL",
}


async def test_railradar_request_and_parsing() -> None:
    seen: list[httpx.Request] = []

    def handler(r: httpx.Request) -> httpx.Response:
        seen.append(r)
        return httpx.Response(
            200,
            json=railradar_body(AVAILABLE_DAY, WAITLIST_DAY),
            headers={"X-RateLimit-Remaining-Month": "377", "X-RateLimit-Remaining-Min": "29"},
        )

    p = RailRadarProvider(KEY, client=transport(handler))
    answer = await p.check(request())
    assert len(seen) == 1
    assert seen[0].url.path == "/v1/trains/12951/seats"
    assert dict(seen[0].url.params) == {
        "source": "MMCT",
        "destination": "NDLS",
        "journeyDate": "2027-01-20",
        "classCode": "3A",
        "quotaCode": "GN",
    }
    assert seen[0].headers["authorization"] == f"Bearer {KEY}"
    assert KEY not in str(seen[0].url)
    c = answer.classes[0]
    assert (c.class_code, c.kind, c.count, c.status) == ("3A", "available", 12, "AVAILABLE 12")
    assert answer.remaining == 377  # the monthly count, not the per-minute one
    assert p.authoritative is False


async def test_railradar_picks_the_journey_date_from_the_calendar() -> None:
    body = railradar_body(AVAILABLE_DAY, WAITLIST_DAY)
    p = RailRadarProvider(KEY, client=transport(lambda r: httpx.Response(200, json=body)))
    req = SeatRequest("12951", "MMCT", "NDLS", date(2027, 1, 21), ("3A",))
    c = (await p.check(req)).classes[0]
    assert (c.kind, c.count) == ("waitlist", 12)
    missing = SeatRequest("12951", "MMCT", "NDLS", date(2027, 1, 22), ("3A",))
    with pytest.raises(ProviderError, match="no forecast"):
        await p.check(missing)


def railradar_error(status: int, code: str, month_left: str | None = None) -> Any:
    headers = {"X-RateLimit-Remaining-Month": month_left} if month_left is not None else {}
    body = {
        "success": False,
        "error": {"code": code, "message": "something"},
        "meta": {"traceId": "c4b4"},
    }
    return lambda r: httpx.Response(status, json=body, headers=headers)


@pytest.mark.parametrize(
    ("status", "code", "month_left", "error", "retryable"),
    [
        (429, "TOO_MANY_REQUESTS", "0", QuotaExceeded, False),  # month used up
        (429, "TOO_MANY_REQUESTS", "120", ProviderError, False),  # per-minute only
        (401, "UNAUTHORIZED", None, ProviderUnavailable, False),  # bad key: pause
        (403, "FORBIDDEN", None, ProviderUnavailable, False),
        (404, "TRAIN_NOT_FOUND", "300", ProviderError, False),
        (400, "INVALID_DATE", "300", ProviderError, False),
        (503, "SERVICE_UNAVAILABLE", "300", ProviderError, True),
        (500, "DB_SCHEMA_ERROR", "300", ProviderError, False),
    ],
)
async def test_railradar_errors(
    status: int, code: str, month_left: str | None, error: type[Exception], retryable: bool
) -> None:
    p = RailRadarProvider(KEY, client=transport(railradar_error(status, code, month_left)))
    with pytest.raises(ProviderError) as e:
        await p.check(request())
    assert type(e.value) is error
    assert e.value.retryable is retryable
    assert KEY not in str(e.value)


async def test_railradar_train_not_running_is_an_answer() -> None:
    p = RailRadarProvider(KEY, client=transport(railradar_error(422, "TRAIN_NOT_RUNNING", "300")))
    c = (await p.check(request())).classes[0]
    assert c.kind == "not_available"


# --- RailRadar as a sparing fallback ------------------------------------------


def fallback_service(
    primary: Any, backup: Any, monthly: int = 400, daily: int = 20, **config: Any
) -> SeatService:
    store = MemoryStore()
    slots = [
        ProviderSlot(primary, Budget(store, primary.name, 500, now=lambda: NOW)),
        ProviderSlot(
            backup,
            Budget(store, backup.name, monthly, "month", now=lambda: NOW, reserve=100),
            fallback=True,
            daily=Budget(store, backup.name, daily, "day", now=lambda: NOW),
        ),
    ]
    return SeatService(slots, store, SeatConfig(retry_base_seconds=0, **config), now=lambda: NOW)


async def test_fallback_is_never_used_by_automatic_checks() -> None:
    primary = Scripted(ProviderUnavailable("feed not set up"), name="primary")
    backup = Scripted("AVAILABLE-0002", name="railradar")
    service = fallback_service(primary, backup)
    results = await collect(service, [leg(days_ahead=d) for d in (3, 4, 5)])
    assert {r.status for r in results.values()} == {"not_checked"}
    assert backup.calls == 0
    # The button does reach it.
    result = await service.check(leg(days_ahead=3), "3A")
    assert result.status == "checked" and result.provider == "railradar"
    assert backup.calls == 1


async def test_fallback_on_auto_can_be_turned_on() -> None:
    primary = Scripted(ProviderUnavailable("feed not set up"), name="primary")
    backup = Scripted("AVAILABLE-0002", name="railradar")
    service = fallback_service(primary, backup, fallback_on_auto=True)
    result = (await collect(service, [leg()]))[leg().key]
    assert result.provider == "railradar"


async def test_fallback_not_asked_when_primary_answers() -> None:
    primary = Scripted("REGRET/WL", name="primary")
    backup = Scripted("AVAILABLE-0002", name="railradar")
    service = fallback_service(primary, backup)
    result = await service.check(leg(), "3A")
    assert result.provider == "primary" and result.classes[0].kind == "regret"
    assert backup.calls == 0


async def test_fallback_is_not_retried_and_its_answer_is_cached_longer() -> None:
    primary = Scripted(ProviderError("no availability in the answer"), name="primary")
    backup = Scripted(ProviderError("boom", retryable=True), "RAC 2", name="railradar")
    service = fallback_service(primary, backup, retries=2)
    first = await service.check(leg(days_ahead=1), "3A")
    assert first.status == "error"
    assert backup.calls == 1  # no retries on the fallback
    second = await service.check(leg(days_ahead=1), "3A")
    assert second.provider == "railradar" and backup.calls == 2
    # Tomorrow's journey would normally be cached 3 minutes; a fallback
    # answer stays at least 6 hours.
    cache_key = f"{service._request(leg(days_ahead=1), '3A', primary).cache_key}:3A"
    assert isinstance(service.store, MemoryStore)
    expires = service.store._data[cache_key][1]
    assert expires - time.monotonic() > 5 * 3600
    third = await service.check(leg(days_ahead=1), "3A")
    assert third.cached and backup.calls == 2


async def test_fallback_daily_and_monthly_caps() -> None:
    primary = Scripted(ProviderUnavailable("feed not set up"), name="primary")
    backup = Scripted("AVAILABLE-0002", name="railradar")
    service = fallback_service(primary, backup, monthly=400, daily=2)
    statuses = [(await service.check(leg(days_ahead=d), "3A")).status for d in (3, 4, 5)]
    assert statuses == ["checked", "checked", "budget_exhausted"]
    assert backup.calls == 2
    slot = service.slots[1]
    assert await slot.budget.used() == 2  # the refused third call was given back
    assert await slot.remaining() == 0


async def test_fallback_keeps_a_margin_below_railradars_own_count() -> None:
    store = MemoryStore()
    budget = Budget(store, "railradar", 400, "month", now=lambda: NOW, reserve=100)
    await budget.observe_remaining(150)  # RailRadar says 150 left on the plan
    assert await budget.remaining() == 50  # we spend at most 50 more of them
    await budget.observe_remaining(90)
    assert await budget.remaining() == 0


async def test_quota_header_and_429_stop_the_fallback_for_the_month() -> None:
    primary = Scripted(ProviderUnavailable("feed not set up"), name="primary")
    backup = Scripted(QuotaExceeded("railradar: HTTP 429"), name="railradar")
    service = fallback_service(primary, backup)
    assert (await service.check(leg(days_ahead=3), "3A")).status == "budget_exhausted"
    assert (await service.check(leg(days_ahead=4), "3A")).status == "budget_exhausted"
    assert backup.calls == 1


async def test_feed_not_set_up_answer_from_indianrailapi() -> None:
    # The real answer seen on 18 Dec 2026, with the key working.
    body = {
        "responseCode": "202",
        "status": "PENDING_UPSTREAM",
        "message": "Configure UpstreamRailServices:BaseUrl for live seat availability feed.",
        "trainNo": "12951",
        "from": "MMCT",
        "to": "NDLS",
        "classCode": "3A",
        "quota": "GN",
        "fare": None,
        "availability": [],
    }
    p = IndianRailApiProvider(KEY, client=transport(lambda r: httpx.Response(200, json=body)))
    with pytest.raises(ProviderUnavailable):
        await p.check(request())


async def test_unavailable_provider_is_paused_so_it_spends_one_request() -> None:
    provider = Scripted(ProviderUnavailable("feed not set up"), name="primary")
    service = service_with(provider)
    results = await collect(service, [leg(days_ahead=3)])
    assert results[leg(days_ahead=3).key].status == "error"
    assert await service.auto_allowed() is False
    more = await collect(service, [leg(days_ahead=d) for d in (4, 5, 6)])
    assert {r.status for r in more.values()} == {"error"}
    assert provider.calls == 1
    assert await service.primary.budget.used() == 1
    assert (await service.status())["providers"][0]["paused"] is True


async def test_unavailable_primary_falls_back() -> None:
    primary = Scripted(ProviderUnavailable("feed not set up"), name="primary")
    backup = Scripted("AVAILABLE-0002", name="backup")
    service = service_with(primary, backup)
    result = (await collect(service, [leg()]))[leg().key]
    assert result.provider == "backup" and result.status == "checked"
