"""Reads the GTFS files the timetable build needs, from a .zip or a folder.

Only facts are kept (train number and name, station codes, names and
coordinates, times, running days), as DECISIONS.md R2-Q2 asks. Shapes are not
read.
"""

import csv
import io
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


@dataclass(frozen=True)
class Stop:
    code: str
    name: str
    lat: float | None
    lon: float | None


@dataclass(frozen=True)
class Calendar:
    first_day: date
    last_day: date
    weekdays: int  # bit 0 Monday ... bit 6 Sunday


@dataclass
class Trip:
    number: str
    name: str
    service_id: str
    # (station code, arrival, departure), minutes after midnight of the service day.
    stops: list[tuple[str, int, int]] = field(default_factory=list)


@dataclass
class Feed:
    version: str
    publisher: str
    stops: dict[str, Stop]
    calendars: dict[str, Calendar]
    trips: dict[str, Trip]


def _rows(source: Path, name: str) -> Iterator[dict[str, str]]:
    if source.is_dir():
        with (source / name).open(encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f)
    else:
        with zipfile.ZipFile(source) as z, z.open(name) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
            yield from csv.DictReader(text)


def _minutes(value: str) -> int:
    """GTFS time ("36:25:00", may pass 24:00) to whole minutes."""
    hours, minutes, *_ = value.strip().split(":")
    return int(hours) * 60 + int(minutes)


def _day(value: str) -> date:
    return date(int(value[:4]), int(value[4:6]), int(value[6:8]))


def _coord(value: str) -> float | None:
    try:
        number = float(value)
    except ValueError:
        return None
    return number if number != 0.0 else None


_DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def calendar_from_service_id(service_id: str) -> Calendar | None:
    """This feed names services like "Mon-Wed-Fri_20260329-20270830" (running
    days, then first and last date). About 200 trips point at a service_id
    that calendar.txt lacks; their running days are read from the name."""
    try:
        days, dates = service_id.split("_", 1)
        first, last = dates.split("-", 1)
        weekdays = sum(1 << _DAY_NAMES.index(d) for d in days.split("-"))
        calendar = Calendar(_day(first), _day(last), weekdays)
    except ValueError:
        return None
    return calendar if calendar.first_day <= calendar.last_day else None


def read_feed(source: Path) -> Feed:
    info = next(_rows(source, "feed_info.txt"), {})
    stops = {
        r["stop_id"]: Stop(
            r["stop_id"], r["stop_name"].strip(), _coord(r["stop_lat"]), _coord(r["stop_lon"])
        )
        for r in _rows(source, "stops.txt")
    }
    calendars = {
        r["service_id"]: Calendar(
            _day(r["start_date"]),
            _day(r["end_date"]),
            sum(1 << i for i, d in enumerate(WEEKDAYS) if r[d] == "1"),
        )
        for r in _rows(source, "calendar.txt")
    }
    names = {
        r["route_id"]: (r["route_short_name"].strip(), r["route_long_name"].strip())
        for r in _rows(source, "routes.txt")
    }
    trips: dict[str, Trip] = {}
    for r in _rows(source, "trips.txt"):
        number, name = names.get(r["route_id"], (r["trip_id"], ""))
        trips[r["trip_id"]] = Trip(number or r["trip_id"], name, r["service_id"])

    sequenced: dict[str, list[tuple[int, str, int, int]]] = {}
    for r in _rows(source, "stop_times.txt"):
        if r["trip_id"] not in trips:
            continue
        sequenced.setdefault(r["trip_id"], []).append(
            (
                int(r["stop_sequence"]),
                r["stop_id"],
                _minutes(r["arrival_time"] or r["departure_time"]),
                _minutes(r["departure_time"] or r["arrival_time"]),
            )
        )
    for trip_id, rows in sequenced.items():
        rows.sort()
        trips[trip_id].stops = [(code, arr, dep) for _, code, arr, dep in rows]

    return Feed(
        version=info.get("feed_version", "unknown"),
        publisher=info.get("feed_publisher_name", ""),
        stops=stops,
        calendars=calendars,
        trips=trips,
    )
