"""Request budgets per provider (DECISIONS.md R3-Q3).

indianrailapi.com Standard allows 500 requests a day; RailRadar's free plan
500 a month, of which RailSahiyog spends at most 400 by default (`reserve`
keeps the rest untouched, also against the provider's own count). The count
lives in the store, keyed by the day or month in India Standard Time, so it
resets at midnight IST and is shared by every API worker when the store is
Redis. When a provider reports its own remaining count, the
budget never shows more than that.
"""

from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from typing import Final, Literal

from railsahiyog_api.seats.store import Store

IST: Final = timezone(timedelta(hours=5, minutes=30), "IST")
Period = Literal["day", "month"]


class Budget:
    def __init__(
        self,
        store: Store,
        name: str,
        limit: int,
        period: Period = "day",
        now: Callable[[], datetime] = lambda: datetime.now(IST),
        reserve: int = 0,
    ) -> None:
        self.store = store
        self.name = name
        self.limit = limit
        self.period = period
        # Requests on the plan that are never spent: the provider's own
        # remaining count is read as this much lower.
        self.reserve = reserve
        self._now = now

    def _today(self) -> date:
        return self._now().astimezone(IST).date()

    def _key(self) -> str:
        d = self._today()
        stamp = f"{d:%Y%m%d}" if self.period == "day" else f"{d:%Y%m}"
        return f"seatbudget:{self.name}:{stamp}"

    def _ttl(self) -> int:
        # Keep the counter a little past the end of its period.
        return 2 * 86_400 if self.period == "day" else 33 * 86_400

    async def used(self) -> int:
        value = await self.store.get(self._key())
        return int(value) if value else 0

    async def remaining(self) -> int:
        return max(0, self.limit - await self.used())

    async def take(self, calls: int = 1) -> bool:
        """Reserves `calls` requests; False when that would pass the limit."""
        if await self.remaining() < calls:
            return False
        used = await self.store.incr(self._key(), calls, self._ttl())
        if used > self.limit:
            # Lost a race with another worker: give the requests back.
            await self.store.incr(self._key(), -calls, self._ttl())
            return False
        return True

    async def release(self, calls: int = 1) -> None:
        """Gives back requests that were taken but not spent."""
        await self.store.incr(self._key(), -calls, self._ttl())

    async def observe_remaining(self, remaining: int) -> None:
        """Lines the count up with the provider's own figure, if it is lower."""
        used = await self.used()
        floor = self.limit - max(0, remaining - self.reserve)
        if floor > used:
            await self.store.incr(self._key(), floor - used, self._ttl())

    async def exhaust(self) -> None:
        """The provider said the quota is used up."""
        used = await self.used()
        if used < self.limit:
            await self.store.incr(self._key(), self.limit - used, self._ttl())
