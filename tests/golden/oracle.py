"""Brute-force reference search, written separately from the Rust core.

It lists every direct and one-change journey by plain enumeration, with no
pruning beyond the agreed rules (wait window, same-city transfers, detour
ellipse, duration caps), then takes the Pareto set over (later departure,
earlier arrival, fewer changes). The search core must find exactly the same
set. It is slow, so it is only used in tests.
"""

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

DAY = 1440

# Must match SearchOptions::default() in crates/search-core/src/search.rs.
DETOUR_ALPHA = 1.5
SHORT_TRIP_ALPHA = 2.0
SHORT_TRIP_KM = 150.0
LONG_TRIP_KM = 500.0
DETOUR_SLACK_KM = 25.0
DURATION_FACTOR = 2.0
MAX_DURATION = 72 * 60


def weekday(day: int) -> int:
    return (day + 3) % 7


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(math.sqrt(h))


@dataclass(frozen=True)
class Run:
    train: int
    service_day: int


class Oracle:
    def __init__(self, build: dict[str, Any]) -> None:
        self.codes = [s[0] for s in build["stations"]]
        self.index = {c: i for i, c in enumerate(self.codes)}
        self.coords = {i: (s[2], s[3]) for i, s in enumerate(build["stations"]) if s[2] is not None}
        self.trains = build["trains"]
        # station -> [(train, stop position)]
        self.calls: dict[int, list[tuple[int, int]]] = defaultdict(list)
        for t, train in enumerate(self.trains):
            stops = train[6]
            for pos, (station, _, _) in enumerate(stops[:-1]):
                self.calls[station].append((t, pos))
        self.transfers: dict[int, list[tuple[int, int]]] = defaultdict(list)
        for a, b, minutes, _ in build["transfers"]:
            self.transfers[self.index[a]].append((self.index[b], minutes))

    def runs_on(self, t: int, day: int) -> bool:
        _, _, _, first, last, weekdays, _ = self.trains[t]
        return bool(first <= day <= last and weekdays & (1 << weekday(day)))

    def departures(
        self, station: int, date: int, lo: int, hi: int
    ) -> list[tuple[int, int, int, int]]:
        """(train, position, service day, departure) leaving in [lo, hi]."""
        out = []
        for t, pos in self.calls[station]:
            dep_offset = self.trains[t][6][pos][2]
            # Service days whose departure from here can fall in [lo, hi].
            for sd in range(
                date + (lo - dep_offset) // DAY - 1, date + (hi - dep_offset) // DAY + 2
            ):
                dep = (sd - date) * DAY + dep_offset
                if lo <= dep <= hi and self.runs_on(t, sd):
                    out.append((t, pos, sd, dep))
        return out

    def ellipse(self, sources: list[int], targets: list[int]) -> float | None:
        pairs = [
            distance_km(self.coords[s], self.coords[t])
            for s in sources
            for t in targets
            if s in self.coords and t in self.coords
        ]
        if not pairs:
            return None
        d = min(pairs)
        if d <= SHORT_TRIP_KM:
            alpha = SHORT_TRIP_ALPHA
        elif d >= LONG_TRIP_KM:
            alpha = DETOUR_ALPHA
        else:
            f = (d - SHORT_TRIP_KM) / (LONG_TRIP_KM - SHORT_TRIP_KM)
            alpha = SHORT_TRIP_ALPHA + f * (DETOUR_ALPHA - SHORT_TRIP_ALPHA)
        return alpha * d + DETOUR_SLACK_KM

    def search(
        self,
        sources: list[str],
        targets: list[str],
        date: int,
        depart_after: int = 0,
        depart_before: int = DAY - 1,
        max_changes: int = 1,
        max_wait: int = 360,
    ) -> set[tuple[int, int, int]]:
        """Pareto set of (departure, arrival, changes); times in minutes after
        midnight of `date`."""
        src = [self.index[c] for c in sources]
        dst = [self.index[c] for c in targets]
        src_set, dst_set = set(src), set(dst)
        limit = self.ellipse(src, dst)

        def inside(station: int) -> bool:
            if limit is None or station not in self.coords:
                return True
            at = self.coords[station]
            a = min(
                (distance_km(self.coords[s], at) for s in src if s in self.coords), default=None
            )
            b = min(
                (distance_km(self.coords[t], at) for t in dst if t in self.coords), default=None
            )
            return a is None or b is None or a + b <= limit

        def first_target(t: int, after: int) -> int | None:
            for pos, (station, _, _) in enumerate(self.trains[t][6]):
                if pos > after and station in dst_set:
                    return pos
            return None

        found: list[tuple[int, int, int]] = []
        for s in src:
            for t1, p1, sd1, dep in self.departures(s, date, depart_after, depart_before):
                stops1 = self.trains[t1][6]
                base1 = (sd1 - date) * DAY
                hit = first_target(t1, p1)
                if hit is not None:
                    found.append((dep, base1 + stops1[hit][1], 0))
                if max_changes < 1:
                    continue
                # Change anywhere after boarding and before the first target stop.
                end = hit if hit is not None else len(stops1)
                for q in range(p1 + 1, end):
                    x, arr_x, _ = stops1[q]
                    arr = base1 + arr_x
                    if x in src_set or not inside(x):
                        continue
                    for y, transfer in [(x, 0), *self.transfers[x]]:
                        if y in src_set or y in dst_set or (y != x and not inside(y)):
                            continue
                        for t2, p2, sd2, _ in self.departures(
                            y, date, arr + transfer, arr + max_wait
                        ):
                            if t2 == t1:
                                continue
                            hit2 = first_target(t2, p2)
                            if hit2 is not None:
                                arr2 = (sd2 - date) * DAY + self.trains[t2][6][hit2][1]
                                found.append((dep, arr2, 1))
        found = [j for j in found if j[1] - j[0] <= MAX_DURATION]
        if not found:
            return set()
        fastest = min(a - d for d, a, _ in found)
        cap = min(math.ceil(fastest * DURATION_FACTOR), MAX_DURATION)
        found = [j for j in found if j[1] - j[0] <= cap]
        unique = set(found)
        return {
            j
            for j in unique
            if not any(k != j and k[0] >= j[0] and k[1] <= j[1] and k[2] <= j[2] for k in unique)
        }


class MultiOracle(Oracle):
    """Reference search for any number of changes (0 to 4).

    For one departure from the source and a change budget k, the Pareto set
    over (departure, arrival, changes) only needs the earliest arrival with
    at most k changes. That is computed by plain recursion over "on train run
    R, just reached stop i, k changes left", memoised, with no pruning beyond
    the agreed rules. Nothing here assumes that arriving at a station earlier
    is better, so the max-wait trap (RESEARCH.md 9.1) cannot hide journeys.
    """

    def search(
        self,
        sources: list[str],
        targets: list[str],
        date: int,
        depart_after: int = 0,
        depart_before: int = DAY - 1,
        max_changes: int = 1,
        max_wait: int = 360,
    ) -> set[tuple[int, int, int]]:
        import sys
        from functools import cache

        sys.setrecursionlimit(max(sys.getrecursionlimit(), 100_000))
        src = [self.index[c] for c in sources]
        dst = [self.index[c] for c in targets]
        src_set, dst_set = set(src), set(dst)
        limit = self.ellipse(src, dst)

        @cache
        def inside(station: int) -> bool:
            if limit is None or station not in self.coords:
                return True
            at = self.coords[station]
            a = min(
                (distance_km(self.coords[s], at) for s in src if s in self.coords), default=None
            )
            b = min(
                (distance_km(self.coords[t], at) for t in dst if t in self.coords), default=None
            )
            return a is None or b is None or a + b <= limit

        never = 10**9

        @cache
        def best(t: int, sd: int, pos: int, k: int) -> int:
            """Earliest arrival at a target, on run (t, sd) having just reached
            stop `pos`, with at most k more changes."""
            stops = self.trains[t][6]
            if pos >= len(stops):
                return never
            station, arr_offset, _ = stops[pos]
            arr = (sd - date) * DAY + arr_offset
            if station in dst_set:
                return arr  # Riding on only arrives later.
            out = best(t, sd, pos + 1, k)
            if k == 0 or station in src_set or not inside(station):
                return out
            for y, transfer in [(station, 0), *self.transfers[station]]:
                if y in src_set or y in dst_set or (y != station and not inside(y)):
                    continue
                for t2, p2, sd2, _ in self.departures(y, date, arr + transfer, arr + max_wait):
                    if t2 == t:
                        continue
                    out = min(out, best(t2, sd2, p2 + 1, k - 1))
            return out

        found: list[tuple[int, int, int]] = []
        for s in src:
            for t1, p1, sd1, dep in self.departures(s, date, depart_after, depart_before):
                for k in range(max_changes + 1):
                    arr = best(t1, sd1, p1 + 1, k)
                    if arr < never:
                        found.append((dep, arr, k))
        found = [j for j in found if j[1] - j[0] <= MAX_DURATION]
        if not found:
            return set()
        fastest = min(a - d for d, a, _ in found)
        cap = min(math.ceil(fastest * DURATION_FACTOR), MAX_DURATION)
        found = [j for j in found if j[1] - j[0] <= cap]
        unique = set(found)
        return {
            j
            for j in unique
            if not any(k != j and k[0] >= j[0] and k[1] <= j[1] and k[2] <= j[2] for k in unique)
        }
