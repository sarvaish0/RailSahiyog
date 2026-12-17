"""Builds the timetable file the search loads, from a GTFS feed and data/ tables.

    python -m railsahiyog_api.timetable.build --gtfs path/to/feed.zip

writes data/build/timetable.json.gz (gzipped JSON, not committed). Freight,
parcel and suburban trains are dropped (DECISIONS.md R1-Q5); every train keeps
its category so the app can mark unreserved trains.
"""

import argparse
import csv
import gzip
import hashlib
import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final

from railsahiyog_api.timetable.categories import EXCLUDED, classify
from railsahiyog_api.timetable.gtfs import Feed, calendar_from_service_id, read_feed
from railsahiyog_api.timetable.places import read_cities, read_transfers

FORMAT: Final = 1
EPOCH: Final = date(1970, 1, 1)
REPO_ROOT: Final = Path(__file__).resolve().parents[5]
DEFAULT_DATA_DIR: Final = REPO_ROOT / "data"
DEFAULT_OUT: Final = DEFAULT_DATA_DIR / "build" / "timetable.json.gz"


def day_number(d: date) -> int:
    return (d - EPOCH).days


@dataclass(frozen=True)
class Override:
    category: str
    source: str


def read_overrides(path: Path) -> dict[str, Override]:
    with path.open(encoding="utf-8", newline="") as f:
        return {
            row["train"].strip(): Override(row["category"].strip(), row["source"].strip())
            for row in csv.DictReader(f)
            if row["train"].strip()
        }


def _times_ok(stops: list[tuple[str, int, int]]) -> bool:
    previous = -1
    for _, arrival, departure in stops:
        if arrival < previous or departure < arrival:
            return False
        previous = departure
    return True


def build(feed: Feed, data_dir: Path) -> dict[str, Any]:
    overrides = read_overrides(data_dir / "train_overrides.csv")
    dropped: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    trains: list[list[Any]] = []
    used: set[str] = set()
    pending: list[tuple[str, str, str, int, int, int, list[tuple[str, int, int]]]] = []

    for trip in sorted(feed.trips.values(), key=lambda t: t.number):
        override = overrides.get(trip.number)
        category = override.category if override else classify(trip.number, trip.name)
        if category in EXCLUDED:
            dropped[category] += 1
            continue
        calendar = feed.calendars.get(trip.service_id)
        if calendar is None:
            calendar = calendar_from_service_id(trip.service_id)
            if calendar is not None:
                dropped["kept_calendar_from_service_id"] += 1
        if calendar is None or calendar.weekdays == 0:
            dropped["no_running_days"] += 1
            continue
        if len(trip.stops) < 2 or any(code not in feed.stops for code, _, _ in trip.stops):
            dropped["bad_stops"] += 1
            continue
        if not _times_ok(trip.stops):
            dropped["bad_times"] += 1
            continue
        categories[category] += 1
        used.update(code for code, _, _ in trip.stops)
        pending.append(
            (
                trip.number,
                trip.name,
                category,
                day_number(calendar.first_day),
                day_number(calendar.last_day),
                calendar.weekdays,
                trip.stops,
            )
        )

    cities = read_cities(data_dir / "cities.csv")
    city_codes = {code for city in cities for code in city.stations}
    station_codes = sorted(used | (city_codes & feed.stops.keys()))
    index = {code: i for i, code in enumerate(station_codes)}
    stations = [
        [code, feed.stops[code].name, feed.stops[code].lat, feed.stops[code].lon]
        for code in station_codes
    ]
    for number, name, category, first, last, weekdays, stops in pending:
        rows = [[index[code], arrival, departure] for code, arrival, departure in stops]
        trains.append([number, name, category, first, last, weekdays, rows])

    transfers = read_transfers(data_dir / "transfers.csv", cities, set(station_codes))
    body: dict[str, Any] = {
        "format": FORMAT,
        "feed_version": feed.version,
        "attribution": f"Timetable facts from the Indian Railways GTFS feed by {feed.publisher}",
        "stations": stations,
        "trains": trains,
        "cities": [
            {
                "name": c.name,
                "aliases": list(c.aliases),
                "stations": [s for s in c.stations if s in index],
            }
            for c in cities
        ],
        "transfers": [[t.from_code, t.to_code, t.minutes, t.checked] for t in transfers],
        "stats": {
            "trains": len(trains),
            "stations": len(stations),
            "categories": dict(sorted(categories.items())),
            "dropped": {k: v for k, v in sorted(dropped.items()) if not k.startswith("kept_")},
            "calendar_from_service_id": dropped["kept_calendar_from_service_id"],
        },
    }
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:8]
    body["version"] = f"{feed.version}.{digest}"
    return body


def write(body: dict[str, Any], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    with tmp.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as f:
        f.write(json.dumps(body, separators=(",", ":")).encode())
    tmp.replace(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    parser.add_argument("--gtfs", type=Path, required=True, help="GTFS .zip file or folder")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_DIR, help="data/ folder")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output file")
    args = parser.parse_args(argv)

    started = datetime.now(UTC)
    body = build(read_feed(args.gtfs), args.data)
    write(body, args.out)
    seconds = (datetime.now(UTC) - started).total_seconds()
    stats = body["stats"]
    print(f"Wrote {args.out} (version {body['version']}) in {seconds:.1f} s")
    print(f"  {stats['trains']} trains, {stats['stations']} stations")
    print(f"  dropped: {stats['dropped']}")
    print(f"  running days read from service_id: {stats['calendar_from_service_id']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
