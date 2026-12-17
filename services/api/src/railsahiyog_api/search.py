"""Journey search: loads the timetable build into the Rust core and answers queries."""

import gzip
import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Final

import railsahiyog_search

from railsahiyog_api import models
from railsahiyog_api.seats.types import LegToCheck, leg_key, parse_leg_key
from railsahiyog_api.timetable.build import EPOCH, FORMAT, day_number
from railsahiyog_api.timetable.categories import UNRESERVED

IST: Final = timezone(timedelta(hours=5, minutes=30), "IST")


class SearchError(Exception):
    """A query the timetable cannot answer; `status` is the HTTP status to send."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class Params:
    origin: str
    destination: str
    date: date
    depart_after: time | None = None
    depart_before: time | None = None
    max_changes: int = 1
    max_wait_minutes: int = 360
    sort: models.SortOrder = "best"
    reserved_only: bool = False
    limit: int = 10
    offset: int = 0


def diversify(cards: list[dict[str, Any]], n: int) -> list[dict[str, Any]]:
    """Makes sure the first `n` "Best" cards include the fastest journey, the
    one with fewest changes and the one with the shortest wait (RESEARCH.md
    9.4), moving them up in place of the lowest-ranked cards. Order is kept
    otherwise."""
    if len(cards) <= n:
        return cards
    rank = {id(c): i for i, c in enumerate(cards)}
    picks = [
        min(cards, key=lambda c: (c["duration"], c["arrival"])),
        min(cards, key=lambda c: (len(c["legs"]), c["arrival"])),
        min(cards, key=lambda c: (c["total_wait"], c["arrival"])),
    ]
    pick_ids = {id(c) for c in picks}
    top, rest = cards[:n], cards[n:]
    for pick in picks:
        if any(c is pick for c in top):
            continue
        movable = [i for i, c in enumerate(top) if id(c) not in pick_ids]
        if not movable:
            break
        rest.append(top.pop(movable[-1]))
        rest = [c for c in rest if c is not pick]
        top.append(pick)
    top.sort(key=lambda c: rank[id(c)])
    rest.sort(key=lambda c: rank[id(c)])
    return top + rest


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def _hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class JourneySearch:
    def __init__(self, build: dict[str, Any]) -> None:
        if build.get("format") != FORMAT:
            raise ValueError(f"timetable build format {build.get('format')}, expected {FORMAT}")
        self.version: str = build["version"]
        self.feed_version: str = build["feed_version"]
        self.attribution: str = build["attribution"]
        self.stats: dict[str, Any] = build["stats"]

        stations: list[list[Any]] = build["stations"]
        self._codes = [s[0] for s in stations]
        self._names = {s[0]: s[1] for s in stations}
        index = {code: i for i, code in enumerate(self._codes)}
        self._categories: dict[str, str] = {}
        # Train number -> runs: (category, first day, last day, weekdays,
        # [(code, departure)]),
        # to check leg keys sent back for seat checks.
        self._runs: dict[str, list[tuple[str, int, int, int, list[tuple[str, int]]]]] = {}
        first_days, last_days = [], []
        trains: list[tuple[str, str, str, int, int, int, list[tuple[int, int, int]]]] = []
        for number, name, category, first, last, weekdays, stops in build["trains"]:
            self._categories[number] = category
            self._runs.setdefault(number, []).append(
                (category, first, last, weekdays, [(stations[s[0]][0], s[2]) for s in stops])
            )
            first_days.append(first)
            last_days.append(last)
            trains.append(
                (number, name, category, first, last, weekdays, [tuple(s) for s in stops])
            )
        self.first_date = EPOCH + timedelta(days=min(first_days))
        self.last_date = EPOCH + timedelta(days=max(last_days))

        self._checked: dict[tuple[str, str], bool] = {}
        transfers = []
        for a, b, minutes, checked in build["transfers"]:
            transfers.append((index[a], index[b], minutes))
            self._checked[(a, b)] = checked

        # Trains calling at each station: ranks busy stations first in the
        # app's station picker.
        calls = [0] * len(stations)
        for *_, stops in build["trains"]:
            for stop in stops:
                calls[stop[0]] += 1
        self.station_list = models.StationList(
            timetable_version=self.version,
            attribution=self.attribution,
            stations=[
                (s[0], s[1], round(s[2], 4), round(s[3], 4), calls[i])
                for i, s in enumerate(stations)
            ],
            cities=[
                models.CityEntry(name=c["name"], aliases=c["aliases"], stations=c["stations"])
                for c in build["cities"]
            ],
        )

        self._places: dict[str, models.Place] = {}
        for city in build["cities"]:
            place = models.Place(
                kind="city",
                name=city["name"],
                stations=[self._ref(code) for code in city["stations"]],
            )
            for key in (city["name"], *city["aliases"]):
                self._places[key.casefold()] = place
        for code in self._codes:
            self._places.setdefault(code.casefold(), self._station_place(code))

        station_rows = [(s[0], s[1], s[2], s[3]) for s in stations]
        self._timetable = railsahiyog_search.Timetable(
            self.version, station_rows, trains, transfers
        )
        # "Reserved trains only" (R1-Q5) searches a copy without unreserved
        # trains, so the engine finds the best reserved journeys instead of
        # filtering a Pareto set that unreserved trains shaped. Same stations,
        # so station indices match.
        self._reserved_timetable = railsahiyog_search.Timetable(
            self.version,
            station_rows,
            [t for t in trains if t[2] not in UNRESERVED],
            transfers,
        )

    @classmethod
    def load(cls, path: Path) -> JourneySearch:
        with gzip.open(path, "rb") as f:
            return cls(json.loads(f.read()))

    def _ref(self, code: str) -> models.StationRef:
        return models.StationRef(code=code, name=self._names[code])

    def _station_place(self, code: str) -> models.Place:
        return models.Place(kind="station", name=self._names[code], stations=[self._ref(code)])

    def resolve(self, text: str) -> models.Place | None:
        """A station code ("NDLS"), or a city name or alias ("Delhi", "Bombay").

        A code typed in capitals names that one station, even where a city has
        the same name: "PUNE" is Pune Jn, "Pune" is every station in Pune.
        """
        text = " ".join(text.split())
        if text in self._names:
            return self._station_place(text)
        key = text.casefold()
        if not key:
            return None
        place = self._places.get(key)
        if place is not None:
            return place
        # Exact station name ("NEW DELHI"), when it names exactly one station.
        matches = [c for c in self._codes if self._names[c].casefold() == key]
        return self._station_place(matches[0]) if len(matches) == 1 else None

    def search(self, p: Params) -> models.SearchResponse:
        origin = self.resolve(p.origin)
        destination = self.resolve(p.destination)
        if origin is None:
            raise SearchError(404, f"Unknown station or city: {p.origin!r}")
        if destination is None:
            raise SearchError(404, f"Unknown station or city: {p.destination!r}")
        if {s.code for s in origin.stations} & {s.code for s in destination.stations}:
            raise SearchError(422, "Origin and destination are the same place")
        if not self.first_date <= p.date <= self.last_date:
            raise SearchError(
                422,
                f"The timetable covers {self.first_date.isoformat()} to "
                f"{self.last_date.isoformat()}",
            )
        after = _minutes(p.depart_after) if p.depart_after else 0
        before = _minutes(p.depart_before) if p.depart_before else 1439
        if before < after:
            raise SearchError(422, "depart_before is earlier than depart_after")

        timetable = self._reserved_timetable if p.reserved_only else self._timetable
        index = timetable.station_index
        raw = timetable.search(
            [i for s in origin.stations if (i := index(s.code)) is not None],
            [i for s in destination.stations if (i := index(s.code)) is not None],
            day_number(p.date),
            depart_after=after,
            depart_before=before,
            max_changes=p.max_changes,
            max_wait_minutes=p.max_wait_minutes,
            sort=p.sort,
        )
        cards = raw["journeys"]
        if p.sort == "best":
            cards = diversify(cards, p.limit)
        page = cards[p.offset : p.offset + p.limit]
        midnight = datetime.combine(p.date, time(0), IST)
        return models.SearchResponse(
            timetable_version=self.version,
            attribution=self.attribution,
            origin=origin,
            destination=destination,
            date=p.date,
            depart_after=_hhmm(after),
            depart_before=_hhmm(before),
            max_changes=p.max_changes,
            max_wait_minutes=p.max_wait_minutes,
            sort=p.sort,
            reserved_only=p.reserved_only,
            total=len(cards),
            offset=p.offset,
            journeys=[self._journey(j, midnight) for j in page],
        )

    def _journey(self, j: dict[str, Any], midnight: datetime) -> models.Journey:
        def at(minutes: int) -> datetime:
            return midnight + timedelta(minutes=minutes)

        def change(c: dict[str, Any]) -> models.Change:
            a, b = c["alight_at"], c["board_at"]
            return models.Change(
                alight_at=self._ref(a),
                board_at=self._ref(b),
                cross_station=a != b,
                transfer_minutes=c["transfer_minutes"],
                transfer_checked=a == b or self._checked.get((a, b), False),
                arrival=at(c["arrival"]),
                departure=at(c["departure"]),
                wait_minutes=c["wait"],
                tight=c["tight"],
            )

        legs = [
            models.Leg(
                train=leg["train"],
                train_name=leg["train_name"],
                category=leg["category"],
                unreserved=leg["category"] in UNRESERVED,
                train_start_date=EPOCH + timedelta(days=leg["service_day"]),
                board=self._ref(leg["from"]),
                alight=self._ref(leg["to"]),
                departure=at(leg["departure"]),
                arrival=at(leg["arrival"]),
                duration_minutes=leg["arrival"] - leg["departure"],
                seat_key=leg_key(leg["train"], leg["from"], leg["to"], at(leg["departure"]).date()),
            )
            for leg in j["legs"]
        ]
        points = [
            models.ChangePoint(recommended=change(c), alternatives=[change(x) for x in alts])
            for c, alts in zip(j["changes"], j["alternatives"], strict=True)
        ]
        return models.Journey(
            departure=at(j["departure"]),
            arrival=at(j["arrival"]),
            duration_minutes=j["duration"],
            changes=len(legs) - 1,
            total_wait_minutes=j["total_wait"],
            tight_connections=j["tight_connections"],
            legs=legs,
            change_points=points,
        )

    def leg_from_key(self, key: str) -> LegToCheck | None:
        """The leg a seat key names, if that train runs it on that date.

        Keys come back from clients, so each is checked against the timetable
        before any provider request is spent on it.
        """
        parsed = parse_leg_key(key)
        if parsed is None:
            return None
        train, board, alight, journey_date = parsed
        day = day_number(journey_date)
        for category, first, last, weekdays, stops in self._runs.get(train, []):
            codes = [code for code, _ in stops]
            if board not in codes or alight not in codes[codes.index(board) + 1 :]:
                continue
            departure = stops[codes.index(board)][1]
            service_day = day - departure // 1440
            weekday = (service_day + 3) % 7
            if not (first <= service_day <= last and weekdays & (1 << weekday)):
                continue
            midnight = datetime.combine(journey_date, time(0), IST)
            return LegToCheck(
                key=key,
                train=train,
                category=category,
                unreserved=category in UNRESERVED,
                board=board,
                alight=alight,
                departure=midnight + timedelta(minutes=departure % 1440),
            )
        return None

    def leg_to_check(self, leg: models.Leg) -> LegToCheck:
        return LegToCheck(
            key=leg.seat_key,
            train=leg.train,
            category=leg.category,
            unreserved=leg.unreserved,
            board=leg.board.code,
            alight=leg.alight.code,
            departure=leg.departure,
        )
