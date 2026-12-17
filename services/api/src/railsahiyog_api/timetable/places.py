"""Same-city station groups and cross-station transfer times (R1-Q7, R3-Q1, R4-Q3).

data/cities.csv lists the stations of each multi-station city. Typing the
city's name, or an alias such as "Bombay", searches all of them at once.
Changing between two stations of the same city takes the time in
data/transfers.csv, or a 90 minute default for pairs nobody has checked yet.
"""

import csv
from dataclasses import dataclass
from itertools import permutations
from pathlib import Path
from typing import Final

DEFAULT_TRANSFER_MINUTES: Final = 90


@dataclass(frozen=True)
class City:
    name: str
    aliases: tuple[str, ...]
    stations: tuple[str, ...]


@dataclass(frozen=True)
class TransferTime:
    from_code: str
    to_code: str
    minutes: int
    checked: bool  # False: the 90 minute default, not checked by hand


def read_cities(path: Path) -> list[City]:
    with path.open(encoding="utf-8", newline="") as f:
        return [
            City(
                name=row["city"].strip(),
                aliases=tuple(a.strip() for a in row["aliases"].split("|") if a.strip()),
                stations=tuple(s.strip() for s in row["stations"].split("|") if s.strip()),
            )
            for row in csv.DictReader(f)
        ]


def read_transfers(path: Path, cities: list[City], known: set[str]) -> list[TransferTime]:
    """Checked times from the table, then the default for every other pair of
    stations in the same city. Stations missing from the timetable are skipped."""
    checked: dict[tuple[str, str], int] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            a, b, minutes = row["from"].strip(), row["to"].strip(), int(row["minutes"])
            checked[(a, b)] = minutes
            checked.setdefault((b, a), minutes)
    out: list[TransferTime] = []
    seen: set[tuple[str, str]] = set()
    for city in cities:
        for a, b in permutations([s for s in city.stations if s in known], 2):
            seen.add((a, b))
            if (a, b) in checked:
                out.append(TransferTime(a, b, checked[(a, b)], True))
            else:
                out.append(TransferTime(a, b, DEFAULT_TRANSFER_MINUTES, False))
    for (a, b), minutes in checked.items():
        if (a, b) not in seen and a in known and b in known:
            out.append(TransferTime(a, b, minutes, True))
    return out
