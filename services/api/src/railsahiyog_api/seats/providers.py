"""Seat availability providers behind one interface (DECISIONS.md R2-Q3).

- `IndianRailApiProvider`: indianrailapi.com v2, the primary (Standard plan,
  500 requests a day). One class per call.
- `RailRadarProvider`: api.railradar.in, the fallback. Its seat data is a
  non-authoritative forecast, and results say so.
- `MockProvider`: deterministic sample answers, so the app runs and tests pass
  with no API key. Results carry provider "mock" and must be shown as sample data.

Request and response formats of the two real providers were taken from public
pages, not from a live call: the indianrailapi.com path comes from an
open-source client of that API (npm `api-railway-api`), and RailRadar's
parameters are not documented publicly. `python -m railsahiyog_api.seats.check`
makes one real call and prints what came back, to confirm the parsing once a
key is in place. The parsers below accept the likely field names and fail
loudly (ProviderError) on anything else.
"""

import asyncio
import hashlib
import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from railsahiyog_api.seats.types import ClassAvailability, SeatRequest, classify_status

log = logging.getLogger(__name__)


class ProviderError(Exception):
    """The provider did not give a usable answer."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class QuotaExceeded(ProviderError):
    """The provider says the plan's request limit is used up."""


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

    GET {base}/api/v2/SeatAvailability/apikey/{key}/TrainNumber/{n}/From/{a}
        /To/{b}/Date/{yyyyMMdd}/Quota/{quota}/Class/{class}

    The key is part of the path, so URLs are never logged and errors are redacted.
    """

    api_key: str
    base_url: str = "https://indianrailapi.com"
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
    """RailRadar `GET /v1/trains/{number}/seats` (forecast, not authoritative).

    The query parameter names (from, to, date, class, quota) are a best guess:
    RailRadar's public page names the endpoint but not its parameters.
    """

    api_key: str
    base_url: str = "https://api.railradar.in"
    timeout: float = 10.0
    name: str = "railradar"
    all_classes: bool = False
    authoritative: bool = False
    client: httpx.AsyncClient | None = None
    _own_client: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        if self.client is None:
            self.client = httpx.AsyncClient(timeout=self.timeout)
            self._own_client = True

    async def check(self, req: SeatRequest) -> ProviderAnswer:
        assert self.client is not None
        classes: list[ClassAvailability] = []
        remaining: int | None = None
        for cls in req.classes:
            data, response = await _get_json(
                self.client,
                f"{self.base_url.rstrip('/')}/v1/trains/{req.train}/seats",
                self.api_key,
                self.name,
                params={
                    "from": req.board,
                    "to": req.alight,
                    "date": req.journey_date.isoformat(),
                    "class": cls,
                    "quota": req.quota,
                },
                headers={"Authorization": self.api_key},
            )
            classes.append(self.parse(data, cls))
            remaining = _remaining_header(response)
        return ProviderAnswer(classes, remaining, calls=len(req.classes))

    def parse(self, data: Any, cls: str) -> ClassAvailability:
        if not isinstance(data, dict):
            raise ProviderError(f"{self.name}: unexpected answer")
        if data.get("success") is False:
            error = data.get("error") or data.get("message") or "request failed"
            text = str(error.get("message", error) if isinstance(error, dict) else error)
            if "limit" in text.lower() or "quota" in text.lower():
                raise QuotaExceeded(f"{self.name}: {text}")
            raise ProviderError(f"{self.name}: {text}")
        payload = data.get("data", data)
        rows: list[Any]
        if isinstance(payload, list):
            rows = payload
        elif isinstance(payload, dict):
            inner = _first(payload, "classes", "availability", "seats")
            rows = inner if isinstance(inner, list) else [payload]
        else:
            rows = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            row_class = _first(row, "class", "classCode", "class_code", "cls")
            if row_class is not None and str(row_class).upper() != cls:
                continue
            status = _first(row, "status", "availability", "currentStatus", "current_status")
            if status is not None:
                kind, count = classify_status(str(status))
                return ClassAvailability(class_code=cls, status=str(status), kind=kind, count=count)
        raise ProviderError(f"{self.name}: no status for class {cls} in the answer")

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
