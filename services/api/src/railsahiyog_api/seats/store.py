"""Key-value store for the seat cache and the request budget: Redis in
production (DECISIONS.md R2-Q6), in memory for development and tests."""

import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Protocol


class Store(Protocol):
    async def get(self, key: str) -> str | None: ...

    async def set(self, key: str, value: str, ttl_seconds: int) -> None: ...

    async def incr(self, key: str, by: int, ttl_seconds: int) -> int:
        """Adds `by` and returns the new value; sets the expiry on creation."""
        ...

    async def aclose(self) -> None: ...


class MemoryStore:
    """Single-process store. Fine for one API worker; use Redis for more."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._data: dict[str, tuple[str, float]] = {}

    def _live(self, key: str) -> str | None:
        item = self._data.get(key)
        if item is None:
            return None
        value, expires = item
        if expires <= self._clock():
            del self._data[key]
            return None
        return value

    async def get(self, key: str) -> str | None:
        return self._live(key)

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self._data[key] = (value, self._clock() + ttl_seconds)

    async def incr(self, key: str, by: int, ttl_seconds: int) -> int:
        current = self._live(key)
        if current is None:
            self._data[key] = (str(by), self._clock() + ttl_seconds)
            return by
        value = int(current) + by
        self._data[key] = (str(value), self._data[key][1])
        return value

    async def aclose(self) -> None:
        return None


class FileStore(MemoryStore):
    """Memory store saved to a JSON file after each change, so the request
    budget survives restarts on a machine with no Redis. One process only."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        super().__init__(clock)
        self._path = path
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            now = clock()
            self._data = {k: (str(v), float(e)) for k, (v, e) in raw.items() if float(e) > now}
        except OSError, ValueError, TypeError:
            self._data = {}

    def _save(self) -> None:
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.write_text(json.dumps(self._data), encoding="utf-8")
        os.replace(tmp, self._path)

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        await super().set(key, value, ttl_seconds)
        self._save()

    async def incr(self, key: str, by: int, ttl_seconds: int) -> int:
        value = await super().incr(key, by, ttl_seconds)
        self._save()
        return value


class RedisStore:
    def __init__(self, url: str) -> None:
        import redis.asyncio as redis

        self._redis = redis.from_url(url, decode_responses=True)

    async def ping(self) -> bool:
        return bool(await self._redis.ping())

    async def get(self, key: str) -> str | None:
        value = await self._redis.get(key)
        return None if value is None else str(value)

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        await self._redis.set(key, value, ex=max(1, ttl_seconds))

    async def incr(self, key: str, by: int, ttl_seconds: int) -> int:
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incrby(key, by)
            pipe.expire(key, max(1, ttl_seconds), nx=True)
            value, _ = await pipe.execute()
        return int(value)

    async def aclose(self) -> None:
        await self._redis.aclose()
