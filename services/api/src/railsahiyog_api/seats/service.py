"""Seat-check orchestration (RESEARCH.md 9.6, DECISIONS.md R2-Q7 and R3-Q3).

For a list of legs, in priority order, it:
- answers without a call where it can: unreserved trains, legs beyond the
  60-day booking window ("booking not open yet"), trains already gone;
- deduplicates legs, serves the cache (TTL shorter as the journey nears),
  and makes one upstream call for concurrent asks of the same leg;
- calls providers in order (primary, then fallback), each within its own
  request budget, with a concurrency limit and retries with backoff; a
  fallback (RailRadar) is asked only when the primary gives no answer, only
  from the "Check seats" button, once, and its answer is cached longer;
- yields each leg's result as soon as it is known, for streaming.
"""

import asyncio
import logging
import weakref
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Literal

from railsahiyog_api.seats.budget import IST, Budget
from railsahiyog_api.seats.classes import classes_for, preferred_for
from railsahiyog_api.seats.providers import (
    ProviderError,
    ProviderUnavailable,
    QuotaExceeded,
    SeatProvider,
)
from railsahiyog_api.seats.store import Store
from railsahiyog_api.seats.types import LegToCheck, SeatRequest, SeatResult, has_seats

log = logging.getLogger(__name__)

Booking = Literal["open", "not_open_yet", "departed", "unreserved"]


@dataclass(frozen=True)
class SeatConfig:
    # Bookings open 60 days ahead, not counting the journey date (R2-Q7).
    booking_window_days: int = 60
    # Upstream calls one search may spend on automatic checks (RESEARCH.md 9.6).
    max_calls_per_search: int = 15
    # Auto checks stop when the primary budget has this many requests left (R3-Q3).
    low_remaining: int = 50
    concurrency: int = 4
    retries: int = 2
    retry_base_seconds: float = 0.5
    # Cache lifetimes by how far away the journey is (RESEARCH.md 9.6).
    ttl_far_seconds: int = 2 * 3600  # more than 7 days away
    ttl_week_seconds: int = 20 * 60  # 2 to 7 days away
    ttl_tatkal_seconds: int = 3 * 60  # today or tomorrow (Tatkal window)
    # A provider that says its seat feed is down is not asked again for this long.
    unavailable_pause_seconds: int = 3600
    # Fallback providers (RailRadar, 500 requests a month) answer only the
    # "Check seats" button, never automatic card checks, unless this is on.
    fallback_on_auto: bool = False
    # A fallback answer is kept in the cache at least this long.
    fallback_min_ttl_seconds: int = 6 * 3600


@dataclass
class ProviderSlot:
    provider: SeatProvider
    budget: Budget
    # A backup asked only when the providers before it give no answer: never
    # retried, and skipped on automatic checks (SeatConfig.fallback_on_auto).
    fallback: bool = False
    # Optional second cap, per IST day, so one busy day cannot spend a
    # monthly budget.
    daily: Budget | None = None

    async def remaining(self) -> int:
        left = await self.budget.remaining()
        if self.daily is not None:
            left = min(left, await self.daily.remaining())
        return left

    async def take(self, calls: int) -> bool:
        if not await self.budget.take(calls):
            return False
        if self.daily is not None and not await self.daily.take(calls):
            await self.budget.release(calls)
            return False
        return True


@dataclass
class _LoopState:
    semaphore: asyncio.Semaphore
    inflight: dict[str, asyncio.Future[SeatResult]] = field(default_factory=dict)


@dataclass
class _Spend:
    """Upstream calls spent by one stream, against its cap."""

    cap: int | None
    used: int = 0

    def take(self, calls: int) -> bool:
        if self.cap is not None and self.used + calls > self.cap:
            return False
        self.used += calls
        return True


class SeatService:
    def __init__(
        self,
        slots: list[ProviderSlot],
        store: Store,
        config: SeatConfig | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(IST),
        configured_provider: str | None = None,
    ) -> None:
        if not slots:
            raise ValueError("at least one seat provider is needed")
        self.slots = slots
        self.store = store
        self.config = config or SeatConfig()
        self._now = now
        self.configured_provider = configured_provider or slots[0].provider.name
        self._states: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, _LoopState] = (
            weakref.WeakKeyDictionary()
        )

    @property
    def primary(self) -> ProviderSlot:
        return self.slots[0]

    def _state(self) -> _LoopState:
        loop = asyncio.get_running_loop()
        state = self._states.get(loop)
        if state is None:
            state = _LoopState(asyncio.Semaphore(self.config.concurrency))
            self._states[loop] = state
        return state

    # -- booking window ----------------------------------------------------

    def booking(self, departure: datetime, unreserved: bool) -> tuple[Booking, date | None]:
        """Whether a leg can be checked now, and when booking opens if not."""
        if unreserved:
            return "unreserved", None
        now = self._now().astimezone(IST)
        if departure <= now:
            return "departed", None
        journey_date = departure.astimezone(IST).date()
        opens_on = journey_date - timedelta(days=self.config.booking_window_days)
        if opens_on > now.date():
            return "not_open_yet", opens_on
        return "open", None

    def _ttl(self, journey_date: date) -> int:
        days = (journey_date - self._now().astimezone(IST).date()).days
        if days <= 1:
            return self.config.ttl_tatkal_seconds
        if days <= 7:
            return self.config.ttl_week_seconds
        return self.config.ttl_far_seconds

    # -- budget ------------------------------------------------------------

    def _pause_key(self, slot: ProviderSlot) -> str:
        return f"seatpause:{slot.provider.name}"

    async def paused(self, slot: ProviderSlot) -> bool:
        return await self.store.get(self._pause_key(slot)) is not None

    async def auto_allowed(self) -> bool:
        """Automatic checks for the top cards, unless the budget runs low (R3-Q3)
        or the primary provider's seat feed is down."""
        if await self.paused(self.primary):
            return False
        return await self.primary.budget.remaining() > self.config.low_remaining

    async def status(self) -> dict[str, object]:
        providers = []
        for slot in self.slots:
            providers.append(
                {
                    "name": slot.provider.name,
                    "authoritative": slot.provider.authoritative,
                    "period": slot.budget.period,
                    "limit": slot.budget.limit,
                    "remaining": await slot.budget.remaining(),
                    "daily_limit": slot.daily.limit if slot.daily else None,
                    "daily_remaining": await slot.daily.remaining() if slot.daily else None,
                    "fallback": slot.fallback,
                    "paused": await self.paused(slot),
                }
            )
        return {
            "configured_provider": self.configured_provider,
            "provider": self.primary.provider.name,
            "sample_data": self.primary.provider.name == "mock",
            "auto_checks": await self.auto_allowed(),
            "low_remaining": self.config.low_remaining,
            "providers": providers,
        }

    # -- checks ------------------------------------------------------------

    def _request(self, leg: LegToCheck, preferred: str, provider: SeatProvider) -> SeatRequest:
        journey_date = leg.departure.astimezone(IST).date()
        if provider.all_classes:
            classes = classes_for(leg.category)
        else:
            classes = (preferred_for(leg.category, preferred),)
        return SeatRequest(leg.train, leg.board, leg.alight, journey_date, classes)

    def _quick(self, leg: LegToCheck, preferred: str) -> SeatResult | None:
        booking, opens_on = self.booking(leg.departure, leg.unreserved)
        if booking == "open":
            return None
        messages = {
            "unreserved": "Unreserved train, no seat check",
            "not_open_yet": "Booking not open yet",
            "departed": "This train has already left",
        }
        return SeatResult(
            leg=leg.key,
            status=booking,
            preferred_class=preferred_for(leg.category, preferred),
            booking_opens_on=opens_on,
            message=messages[booking],
        )

    async def stream(
        self,
        legs: list[LegToCheck],
        preferred: str,
        max_calls: int | None = None,
    ) -> AsyncIterator[SeatResult]:
        """Yields one result per distinct leg, quick answers first, then
        provider answers as they arrive. `legs` are in priority order;
        `max_calls` caps the upstream calls this stream may make."""
        seen: set[str] = set()
        pending: list[LegToCheck] = []
        for leg in legs:
            if leg.key in seen:
                continue
            seen.add(leg.key)
            quick = self._quick(leg, preferred)
            if quick is not None:
                yield quick
            else:
                pending.append(leg)
        if not pending:
            return
        spend = _Spend(max_calls)
        tasks = [
            asyncio.ensure_future(self._check(leg, preferred, spend, auto=True)) for leg in pending
        ]
        try:
            for next_done in asyncio.as_completed(tasks):
                yield await next_done
        finally:
            for task in tasks:
                task.cancel()

    async def check(self, leg: LegToCheck, preferred: str) -> SeatResult:
        """One leg, with no per-search cap (the "Check seats" button)."""
        quick = self._quick(leg, preferred)
        if quick is not None:
            return quick
        return await self._check(leg, preferred, _Spend(None), auto=False)

    async def _check(
        self, leg: LegToCheck, preferred: str, spend: _Spend, *, auto: bool
    ) -> SeatResult:
        cache_req = self._request(leg, preferred, self.primary.provider)
        cache_key = f"{cache_req.cache_key}:{preferred}"
        cached = await self.store.get(cache_key)
        if cached is not None:
            result = SeatResult.model_validate_json(cached)
            return result.model_copy(update={"cached": True, "leg": leg.key})
        state = self._state()
        # Automatic checks and the button may reach different providers, so
        # they do not share an in-flight call.
        flight_key = f"{cache_key}:{'auto' if auto else 'button'}"
        running = state.inflight.get(flight_key)
        if running is not None:
            return (await asyncio.shield(running)).model_copy(update={"leg": leg.key})
        future: asyncio.Future[SeatResult] = asyncio.get_running_loop().create_future()
        state.inflight[flight_key] = future
        try:
            async with state.semaphore:
                result = await self._call(leg, preferred, spend, auto)
            if result.status == "checked":
                ttl = self._ttl(cache_req.journey_date)
                if self._is_fallback(result.provider):
                    ttl = max(ttl, self.config.fallback_min_ttl_seconds)
                await self.store.set(cache_key, result.model_dump_json(), ttl)
            future.set_result(result)
            return result
        except BaseException as e:
            future.set_exception(e)
            future.exception()  # Mark retrieved, for waiters that went away.
            raise
        finally:
            del state.inflight[flight_key]

    def _is_fallback(self, provider: str | None) -> bool:
        return any(s.fallback and s.provider.name == provider for s in self.slots)

    async def _call(self, leg: LegToCheck, preferred: str, spend: _Spend, auto: bool) -> SeatResult:
        preferred_here = preferred_for(leg.category, preferred)
        base = SeatResult(leg=leg.key, status="error", preferred_class=preferred_here)
        not_checked = base.model_copy(
            update={
                "status": "not_checked",
                "message": "Not checked automatically; tap Check seats",
            }
        )
        out_of_budget = True
        unavailable = False
        # A fallback left out of an automatic check that could still answer.
        button_could_answer = False
        for slot in self.slots:
            if await self.paused(slot):
                unavailable = True
                continue
            if slot.fallback and auto and not self.config.fallback_on_auto:
                if await slot.remaining() > 0:
                    button_could_answer = True
                continue
            req = self._request(leg, preferred, slot.provider)
            calls = len(req.classes) if not slot.provider.all_classes else 1
            retries = 0 if slot.fallback else self.config.retries
            for attempt in range(retries + 1):
                if not spend.take(calls):
                    return not_checked
                if not await slot.take(calls):
                    # This provider's budget is used up: try the next. If none
                    # answers, the last reason given is the budget.
                    if attempt == 0:
                        out_of_budget, unavailable = True, False
                    break
                out_of_budget = False
                unavailable = False
                try:
                    answer = await slot.provider.check(req)
                except ProviderUnavailable as e:
                    log.warning("%s seat feed unavailable, pausing: %s", slot.provider.name, e)
                    await self.store.set(
                        self._pause_key(slot), "1", self.config.unavailable_pause_seconds
                    )
                    unavailable = True
                    break
                except QuotaExceeded as e:
                    log.warning("%s quota exceeded: %s", slot.provider.name, e)
                    await slot.budget.exhaust()
                    str(e)
                    out_of_budget = True
                    break
                except ProviderError as e:
                    str(e)
                    log.warning("seat check %s via %s failed: %s", leg.key, slot.provider.name, e)
                    if not e.retryable or attempt == retries:
                        break
                    await asyncio.sleep(self.config.retry_base_seconds * 2**attempt)
                    continue
                if answer.remaining is not None:
                    await slot.budget.observe_remaining(answer.remaining)
                return base.model_copy(
                    update={
                        "status": "checked",
                        "classes": answer.classes,
                        "has_seats": has_seats(answer.classes, preferred_here),
                        "provider": slot.provider.name,
                        "authoritative": slot.provider.authoritative,
                        "checked_at": self._now().astimezone(IST),
                    }
                )
        if button_could_answer:
            return not_checked
        if unavailable:
            return base.model_copy(
                update={"message": "Seat availability is not available right now"}
            )
        if out_of_budget:
            return base.model_copy(
                update={
                    "status": "budget_exhausted",
                    "message": "Seat checks are used up for now; try again later",
                }
            )
        return base.model_copy(update={"message": "Seat check failed; try again"})
