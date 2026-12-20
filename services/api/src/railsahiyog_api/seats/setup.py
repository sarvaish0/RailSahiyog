"""Builds the seat service from settings."""

import logging

from railsahiyog_api.config import Settings
from railsahiyog_api.seats.budget import Budget
from railsahiyog_api.seats.providers import (
    IndianRailApiProvider,
    MockProvider,
    RailRadarProvider,
    SeatProvider,
)
from railsahiyog_api.seats.service import ProviderSlot, SeatConfig, SeatService
from railsahiyog_api.seats.store import FileStore, MemoryStore, RedisStore, Store

log = logging.getLogger(__name__)


class SeatSetupError(RuntimeError):
    pass


async def make_store(settings: Settings) -> Store:
    if settings.seat_store == "memory":
        return MemoryStore()
    if settings.seat_store == "file":
        return FileStore(settings.seat_store_path)
    store = RedisStore(settings.redis_url)
    try:
        await store.ping()
    except Exception as e:  # noqa: BLE001 - any connection failure
        if settings.environment == "production":
            raise SeatSetupError(f"Redis not reachable at {settings.redis_url}: {e}") from e
        log.warning("Redis not reachable (%s); seat cache and budget kept in memory", e)
        await store.aclose()
        return MemoryStore()
    return store


def railradar_budgets(settings: Settings, store: Store) -> tuple[Budget, Budget]:
    """RailRadar's monthly cap (with the plan's margin kept back) and daily cap."""
    reserve = max(0, settings.railradar_plan_limit - settings.railradar_monthly_limit)
    monthly = Budget(store, "railradar", settings.railradar_monthly_limit, "month", reserve=reserve)
    return monthly, Budget(store, "railradar", settings.railradar_daily_limit, "day")


def make_slots(settings: Settings, store: Store) -> list[ProviderSlot]:
    timeout = settings.seat_timeout_seconds
    slots: list[ProviderSlot] = []

    def railradar(fallback: bool) -> ProviderSlot | None:
        if settings.railradar_key is None:
            return None
        provider = RailRadarProvider(
            settings.railradar_key.get_secret_value(), settings.railradar_base_url, timeout
        )
        monthly, daily = railradar_budgets(settings, store)
        return ProviderSlot(provider, monthly, fallback=fallback, daily=daily)

    missing = None
    if settings.seat_provider == "indianrailapi":
        if settings.indianrailapi_key is None:
            missing = "RAILSAHIYOG_INDIANRAILAPI_KEY"
        else:
            p: SeatProvider = IndianRailApiProvider(
                settings.indianrailapi_key.get_secret_value(),
                settings.indianrailapi_base_url,
                timeout,
            )
            slots.append(ProviderSlot(p, Budget(store, p.name, settings.indianrailapi_daily_limit)))
    elif settings.seat_provider == "railradar":
        slot = railradar(fallback=False)
        if slot is None:
            missing = "RAILSAHIYOG_RAILRADAR_KEY"
        else:
            slots.append(slot)
    if missing:
        if settings.environment == "production":
            raise SeatSetupError(f"seat provider {settings.seat_provider} needs {missing}")
        log.warning("%s is not set; seat checks use sample (mock) data", missing)
    if slots and settings.seat_fallback == "railradar" and slots[0].provider.name != "railradar":
        slot = railradar(fallback=True)
        if slot is not None:
            slots.append(slot)
    if not slots:
        mock = MockProvider(settings.mock_latency_ms / 1000)
        slots.append(ProviderSlot(mock, Budget(store, mock.name, settings.mock_daily_limit)))
    return slots


async def make_seat_service(settings: Settings) -> SeatService:
    store = await make_store(settings)
    config = SeatConfig(
        booking_window_days=settings.seat_booking_window_days,
        max_calls_per_search=settings.seat_max_calls_per_search,
        low_remaining=settings.seat_low_remaining,
        concurrency=settings.seat_concurrency,
        retries=settings.seat_retries,
        ttl_far_seconds=settings.seat_ttl_far_seconds,
        ttl_week_seconds=settings.seat_ttl_week_seconds,
        ttl_tatkal_seconds=settings.seat_ttl_tatkal_seconds,
        fallback_on_auto=settings.seat_fallback_on_auto,
        fallback_min_ttl_seconds=settings.seat_fallback_min_ttl_seconds,
    )
    return SeatService(
        make_slots(settings, store), store, config, configured_provider=settings.seat_provider
    )


async def close_seat_service(service: SeatService) -> None:
    for slot in service.slots:
        await slot.provider.aclose()
    await service.store.aclose()
