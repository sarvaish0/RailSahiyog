"""Makes one real seat check, to confirm a provider key and the parsing.

    python -m railsahiyog_api.seats.check 12951 MMCT NDLS 2027-01-20 3A
    python -m railsahiyog_api.seats.check --provider railradar 12951 MMCT NDLS 2027-01-20 3A

Reads the key from the environment or services/api/.env, like the API. Spends
one request of the provider's quota. Prints the raw answer (with the key
removed) and what the parser made of it.
"""

import argparse
import asyncio
import json
import sys
from datetime import date

import httpx

from railsahiyog_api.config import Settings
from railsahiyog_api.seats.providers import (
    IndianRailApiProvider,
    ProviderError,
    RailRadarProvider,
    _redact,
)
from railsahiyog_api.seats.service import ProviderSlot
from railsahiyog_api.seats.setup import make_store, railradar_budgets
from railsahiyog_api.seats.types import SeatRequest


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--provider", choices=["indianrailapi", "railradar"], default=None)
    parser.add_argument("train")
    parser.add_argument("board")
    parser.add_argument("alight")
    parser.add_argument("date", type=date.fromisoformat)
    parser.add_argument("seat_class", nargs="?", default="3A")
    args = parser.parse_args(argv)
    settings = Settings()
    name = args.provider or (
        settings.seat_provider if settings.seat_provider != "mock" else "indianrailapi"
    )
    secret = settings.indianrailapi_key if name == "indianrailapi" else settings.railradar_key
    if secret is None:
        var = "INDIANRAILAPI_KEY" if name == "indianrailapi" else "RAILRADAR_KEY"
        print(f"RAILSAHIYOG_{var} is not set (see services/api/README.md)", file=sys.stderr)
        return 2
    key = secret.get_secret_value()
    raw: list[str] = []

    async def log_response(response: httpx.Response) -> None:
        await response.aread()
        raw.append(f"HTTP {response.status_code}\n{response.text}")

    client = httpx.AsyncClient(
        timeout=settings.seat_timeout_seconds, event_hooks={"response": [log_response]}
    )
    provider: IndianRailApiProvider | RailRadarProvider
    if name == "indianrailapi":
        provider = IndianRailApiProvider(key, settings.indianrailapi_base_url, client=client)
    else:
        provider = RailRadarProvider(key, settings.railradar_base_url, client=client)
    req = SeatRequest(args.train, args.board, args.alight, args.date, (args.seat_class,))
    # RailRadar's plan is small: this call counts against the same monthly and
    # daily caps as the API (when the store keeps them, i.e. file or redis).
    slot: ProviderSlot | None = None
    if name == "railradar":
        store = await make_store(settings)
        monthly, daily = railradar_budgets(settings, store)
        slot = ProviderSlot(provider, monthly, fallback=True, daily=daily)
        if not await slot.take(1):
            print("RailRadar budget used up for this month or today; not calling.")
            await client.aclose()
            await store.aclose()
            return 3
    try:
        answer = await provider.check(req)
        status = 0
    except ProviderError as e:
        print(f"Provider error: {e}")
        answer, status = None, 1
    finally:
        await client.aclose()
    if slot is not None:
        if answer is not None and answer.remaining is not None:
            await slot.budget.observe_remaining(answer.remaining)
        print(f"RailRadar budget left: {await slot.remaining()} (this month and today)")
        await slot.budget.store.aclose()
    for text in raw:
        print("Raw answer:\n" + _redact(text, key)[:4000])
    if answer is not None:
        print("Parsed:")
        print(json.dumps([c.model_dump() for c in answer.classes], indent=2))
        print(f"Requests left (from headers): {answer.remaining}")
    return status


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
