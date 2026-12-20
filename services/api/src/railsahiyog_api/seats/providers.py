"""Seat availability providers behind one interface (DECISIONS.md R2-Q3).

- `IndianRailApiProvider`: indianrailapi.com v2, the primary (Standard plan,
  500 requests a day). One class per call.
- `RailRadarProvider`: api.railradar.in, the fallback (free plan, 500 requests
  a month). Its seat data is a non-authoritative forecast, and results say so.
- `MockProvider`: deterministic sample answers, so the app runs and tests pass
  with no API key. Results carry provider "mock" and must be shown as sample data.

Request and response formats were taken from public pages, not from a live
call: the indianrailapi.com path is from its API collection page (host
api.indianrailapi.com); RailRadar's from its documentation
(https://railradar.in/docs/seat-availability, /rate-limits and /errors, read on
19 Dec 2026). `python -m railsahiyog_api.seats.check` makes one real call and
prints what came back, to confirm the parsing once a key is in place. The
parsers fail loudly (ProviderError) on anything they do not recognise.
"""

import asyncio
import hashlib
import logging
from dataclasses import dataclass, field
from typing import Any, ClassVar, Protocol

import httpx

from railsahiyog_api.seats.types import (
    ClassAvailability,
    SeatKind,
    SeatRequest,
    classify_status,
)

log = logging.getLogger(__name__)


class ProviderError(Exception):
    """The provider did not give a usable answer."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class QuotaExceeded(ProviderError):
    """The provider says the plan's request limit is used up."""


class ProviderUnavailable(ProviderError):
    """The provider answered but says its seat feed is not working; asking
    again soon only spends requests."""


@dataclass
class ProviderAnswer:
    classes: list[ClassAvailability]
    # Requests left on the plan, when the provider reports it.
    remaining: int | None = None
    calls: int = 1


class SeatProvider(Protocol):
    name: str
    # True when one call answers every class of a train.
    all_classes: bool
    # False when the data is a forecast, not the railway's own figure.
    authoritative: bool

    async def check(self, req: SeatRequest) -> ProviderAnswer: ...

    async def aclose(self) -> None: ...


def _redact(text: str, secret: str | None) -> str:
    return text.replace(secret, "***") if secret else text


def _remaining_header(response: httpx.Response) -> int | None:
    for name in ("x-ratelimit-remaining", "x-ratelimit-requests-remaining", "ratelimit-remaining"):
        value = response.headers.get(name)
        if value is not None and value.strip().isdigit():
            return int(value)
    return None


def _int_header(response: httpx.Response, name: str) -> int | None:
    value = response.headers.get(name)
    return int(value) if value is not None and value.strip().isdigit() else None


def _first(d: dict[str, Any], *keys: str) -> Any:
    lowered = {k.lower(): v for k, v in d.items()}
    for key in keys:
        if key.lower() in lowered and lowered[key.lower()] not in (None, ""):
            return lowered[key.lower()]
    return None


async def _get_json(
    client: httpx.AsyncClient,
    url: str,
    secret: str | None,
    provider: str,
    **kwargs: Any,
) -> tuple[Any, httpx.Response]:
    try:
        response = await client.get(url, **kwargs)
    except httpx.TimeoutException as e:
        raise ProviderError(f"{provider}: timed out", retryable=True) from e
    except httpx.HTTPError as e:
        raise ProviderError(_redact(f"{provider}: {e}", secret), retryable=True) from e
    if response.status_code == 429:
        raise QuotaExceeded(f"{provider}: rate limit (HTTP 429)")
    if response.status_code in (401, 403):
        # A 403 can also mean the limit was reached (RESEARCH.md 9.6).
        raise QuotaExceeded(f"{provider}: refused (HTTP {response.status_code}); check the key")
    if response.status_code >= 500:
        raise ProviderError(f"{provider}: HTTP {response.status_code}", retryable=True)
    if response.status_code >= 400:
        raise ProviderError(f"{provider}: HTTP {response.status_code}")
    try:
        return response.json(), response
    except ValueError as e:
        raise ProviderError(f"{provider}: answer is not JSON") from e


@dataclass
class IndianRailApiProvider:
    """indianrailapi.com v2 SeatAvailability.

    GET https://api.indianrailapi.com/api/v2/SeatAvailability/apikey/{key}/TrainNumber/{n}/From/{a}
        /To/{b}/Date/{yyyyMMdd}/Quota/{quota}/Class/{class}

    The key is part of the path, so URLs are never logged and errors are redacted.
    """

    api_key: str
    base_url: str = "https://api.indianrailapi.com"
    timeout: float = 10.0
    name: str = "indianrailapi"
    all_classes: bool = False
    authoritative: bool = True
    client: httpx.AsyncClient | None = None
    _own_client: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        if self.client is None:
            self.client = httpx.AsyncClient(timeout=self.timeout)
            self._own_client = True

    def url(self, req: SeatRequest, cls: str) -> str:
        return (
            f"{self.base_url.rstrip('/')}/api/v2/SeatAvailability/apikey/{self.api_key}"
            f"/TrainNumber/{req.train}/From/{req.board}/To/{req.alight}"
            f"/Date/{req.journey_date:%Y%m%d}/Quota/{req.quota}/Class/{cls}"
        )

    async def check(self, req: SeatRequest) -> ProviderAnswer:
        assert self.client is not None
        classes: list[ClassAvailability] = []
        remaining: int | None = None
        for cls in req.classes:
            data, response = await _get_json(
                self.client, self.url(req, cls), self.api_key, self.name
            )
            classes.append(self.parse(data, req, cls))
            remaining = _remaining_header(response)
        return ProviderAnswer(classes, remaining, calls=len(req.classes))

    def parse(self, data: Any, req: SeatRequest, cls: str) -> ClassAvailability:
        if not isinstance(data, dict):
            raise ProviderError(f"{self.name}: unexpected answer")
        code = str(_first(data, "ResponseCode", "response_code") or "200")
        message = str(_first(data, "Message", "message") or "")
        status_word = str(_first(data, "status") or "").upper()
        if code == "202" or "PENDING" in status_word or "UPSTREAM" in message.upper():
            raise ProviderUnavailable(f"{self.name}: seat feed not available ({code} {message})")
        if code != "200":
            if "limit" in message.lower() or "quota" in message.lower() or code == "429":
                raise QuotaExceeded(f"{self.name}: {message or code}")
            if "class" in message.lower() and (
                "exist" in message.lower() or "not" in message.lower()
            ):
                return ClassAvailability(class_code=cls, status=message, kind="not_available")
            raise ProviderError(f"{self.name}: {code} {message}".strip())
        rows = _first(data, "Availability", "Availabilities", "SeatAvailability", "Data")
        if isinstance(rows, dict):
            rows = [rows]
        if isinstance(rows, str):
            rows = [{"Availability": rows}]
        if not isinstance(rows, list) or not rows:
            raise ProviderError(f"{self.name}: no availability in the answer")
        d = req.journey_date
        wanted = {f"{d:%d-%m-%Y}", f"{d:%Y%m%d}", d.isoformat(), f"{d.day}-{d.month}-{d.year}"}
        row = next(
            (
                r
                for r in rows
                if isinstance(r, dict)
                and str(_first(r, "JourneyDate", "Date") or "").strip() in wanted
            ),
            rows[0],
        )
        if not isinstance(row, dict):
            raise ProviderError(f"{self.name}: unexpected availability row")
        status = _first(row, "Availability", "Status", "CurrentStatus", "AvailabilityStatus")
        if status is None:
            raise ProviderError(f"{self.name}: no status in the availability row")
        kind, count = classify_status(str(status))
        return ClassAvailability(class_code=cls, status=str(status), kind=kind, count=count)

    async def aclose(self) -> None:
        if self._own_client and self.client is not None:
            await self.client.aclose()


@dataclass
class RailRadarProvider:
    """RailRadar seat availability forecast (not authoritative).

    GET https://api.railradar.in/v1/trains/{number}/seats
        ?source=MMCT&destination=NDLS&journeyDate=2027-01-20&classCode=3A&quotaCode=GN
    Authorization: Bearer <key>

    One class and quota per call. The answer is a 14-day calendar starting at
    the journey date; only the journey date's entry is used. Every request made
    with a valid key counts against the plan, failed ones included (401 and 403
    do not). Answers carry `X-RateLimit-Remaining-Month`.
    """

    api_key: str
    base_url: str = "https://api.railradar.in"
    timeout: float = 10.0
    name: str = "railradar"
    all_classes: bool = False
    authoritative: bool = False
    client: httpx.AsyncClient | None = None
    _own_client: bool = field(default=False, init=False)

    # statusCode values from the docs' example; anything else is read from
    # the status text.
    _KINDS: ClassVar[dict[str, SeatKind]] = {
        "AVAILABLE": "available",
        "RAC": "rac",
        "WAITLIST": "waitlist",
        "REGRET": "regret",
        "NOT_AVAILABLE": "not_available",
    }

    def __post_init__(self) -> None:
        if self.client is None:
            self.client = httpx.AsyncClient(timeout=self.timeout)
            self._own_client = True

    def params(self, req: SeatRequest, cls: str) -> dict[str, str]:
        return {
            "source": req.board,
            "destination": req.alight,
            "journeyDate": req.journey_date.isoformat(),
            "classCode": cls,
            "quotaCode": req.quota,
        }

    async def check(self, req: SeatRequest) -> ProviderAnswer:
        classes: list[ClassAvailability] = []
        remaining: int | None = None
        for cls in req.classes:
            data, remaining = await self._get(req, cls)
            classes.append(data)
        return ProviderAnswer(classes, remaining, calls=len(req.classes))

    async def _get(self, req: SeatRequest, cls: str) -> tuple[ClassAvailability, int | None]:
        assert self.client is not None
        url = f"{self.base_url.rstrip('/')}/v1/trains/{req.train}/seats"
        try:
            response = await self.client.get(
                url,
                params=self.params(req, cls),
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
        except httpx.TimeoutException as e:
            raise ProviderError(f"{self.name}: timed out", retryable=True) from e
        except httpx.HTTPError as e:
            raise ProviderError(_redact(f"{self.name}: {e}", self.api_key), retryable=True) from e
        remaining = _int_header(response, "x-ratelimit-remaining-month")
        try:
            body: Any = response.json()
        except ValueError:
            body = None
        if (
            response.status_code >= 400
            or not isinstance(body, dict)
            or body.get("success") is False
        ):
            return self._failure(response.status_code, body, remaining, cls), remaining
        return self.parse(body, req, cls), remaining

    def _failure(
        self, status: int, body: Any, remaining: int | None, cls: str
    ) -> ClassAvailability:
        """Turns an error answer into an exception, or into a definite
        "not available" when the train does not run that day."""
        error = body.get("error") if isinstance(body, dict) else None
        code = str(error.get("code", "")) if isinstance(error, dict) else ""
        message = str(error.get("message", "")) if isinstance(error, dict) else ""
        text = f"{self.name}: HTTP {status} {code} {message}".strip()
        if status == 429 or code == "TOO_MANY_REQUESTS":
            # Monthly quota gone, or only the 30-a-minute limit hit.
            if remaining == 0:
                raise QuotaExceeded(text)
            raise ProviderError(text)
        if status in (401, 403):
            # Bad or inactive key: pause instead of burning the month's count.
            raise ProviderUnavailable(f"{text}; check RAILSAHIYOG_RAILRADAR_KEY")
        if status == 422 or code == "TRAIN_NOT_RUNNING":
            return ClassAvailability(
                class_code=cls, status="Train not running on this date", kind="not_available"
            )
        if status >= 500:
            raise ProviderError(text, retryable=code != "DB_SCHEMA_ERROR")
        if not isinstance(body, dict):
            raise ProviderError(f"{self.name}: HTTP {status}, answer is not JSON")
        raise ProviderError(_redact(text, self.api_key))

    def parse(self, body: dict[str, Any], req: SeatRequest, cls: str) -> ClassAvailability:
        data = body.get("data")
        calendar = data.get("calendar") if isinstance(data, dict) else None
        if not isinstance(calendar, list):
            raise ProviderError(f"{self.name}: no calendar in the answer")
        wanted = req.journey_date.isoformat()
        row = next(
            (r for r in calendar if isinstance(r, dict) and str(r.get("date")) == wanted), None
        )
        if row is None:
            raise ProviderError(f"{self.name}: no forecast for {wanted}")
        status = str(row.get("status") or "").strip()
        code = str(row.get("statusCode") or "").upper()
        text_kind, text_count = classify_status(status)
        kind = self._KINDS.get(code, text_kind)
        count: int | None
        if kind == "available" and isinstance(row.get("availableSeats"), int):
            count = row["availableSeats"]
        elif kind == "waitlist" and isinstance(row.get("waitlistNumber"), int):
            count = row["waitlistNumber"]
        else:
            count = text_count if kind in ("available", "rac", "waitlist") else None
        if kind == "unknown" and not status:
            raise ProviderError(f"{self.name}: no status for {wanted}")
        return ClassAvailability(class_code=cls, status=status or code, kind=kind, count=count)

    async def aclose(self) -> None:
        if self._own_client and self.client is not None:
            await self.client.aclose()


@dataclass
class MockProvider:
    """Deterministic sample availability. Never shown as real data."""

    latency_seconds: float = 0.0
    name: str = "mock"
    all_classes: bool = True
    authoritative: bool = True
    calls: int = 0

    _SAMPLES = (
        "AVAILABLE-0042",
        "AVAILABLE-0007",
        "RAC 12",
        "GNWL23/WL10",
        "REGRET/WL",
        "AVAILABLE-0118",
        "GNWL5/WL3",
    )

    async def check(self, req: SeatRequest) -> ProviderAnswer:
        self.calls += 1
        if self.latency_seconds:
            await asyncio.sleep(self.latency_seconds)
        classes = []
        for cls in req.classes:
            seed = f"{req.train}|{req.board}|{req.alight}|{req.journey_date}|{cls}"
            h = int.from_bytes(hashlib.sha256(seed.encode()).digest()[:4], "big")
            status = self._SAMPLES[h % len(self._SAMPLES)]
            kind, count = classify_status(status)
            classes.append(ClassAvailability(class_code=cls, status=status, kind=kind, count=count))
        return ProviderAnswer(classes, None, calls=1)

    async def aclose(self) -> None:
        return None
