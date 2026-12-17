"""Shapes shared by the seat providers, the service and the API."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final, Literal

from pydantic import BaseModel, Field

SeatKind = Literal["available", "rac", "waitlist", "regret", "not_available", "unknown"]

LegStatus = Literal[
    "checked",  # The provider answered; see `classes`.
    "unreserved",  # Unreserved train: no seat check (R1-Q5).
    "not_open_yet",  # Beyond the 60-day booking window (R2-Q7); no call made.
    "departed",  # The train has already left the boarding station.
    "not_checked",  # Skipped to save the budget: the client shows "Check seats".
    "budget_exhausted",  # Today's provider quota is used up.
    "error",  # Every provider failed; the client can retry with the button.
]

LEG_KEY: Final = re.compile(r"^([0-9A-Z]{1,6})-([0-9A-Z]{1,8})-([0-9A-Z]{1,8})-(\d{8})$")


def leg_key(train: str, board: str, alight: str, journey_date: date) -> str:
    """Stable id of a leg for seat checks: `12951-MMCT-NDLS-20270120`.

    The date is the day the train leaves the boarding station, which is the
    journey date a ticket for this leg would carry.
    """
    return f"{train}-{board}-{alight}-{journey_date:%Y%m%d}"


def parse_leg_key(key: str) -> tuple[str, str, str, date] | None:
    m = LEG_KEY.match(key)
    if not m:
        return None
    train, board, alight, d = m.groups()
    try:
        day = date(int(d[:4]), int(d[4:6]), int(d[6:]))
    except ValueError:
        return None
    return train, board, alight, day


@dataclass(frozen=True)
class SeatRequest:
    """One provider question: these classes on this leg, on this date."""

    train: str
    board: str
    alight: str
    journey_date: date
    classes: tuple[str, ...]
    quota: str = "GN"

    @property
    def cache_key(self) -> str:
        classes = ",".join(self.classes)
        return (
            f"seat:v1:{self.train}:{self.board}:{self.alight}:"
            f"{self.journey_date:%Y%m%d}:{self.quota}:{classes}"
        )


class ClassAvailability(BaseModel):
    class_code: str = Field(description="1A, 2A, 3A, 3E, SL, CC, EC or 2S")
    status: str = Field(description="Status text as the provider gave it")
    kind: SeatKind
    count: int | None = Field(
        default=None, description="Seats free, RAC number or waitlist number, when known"
    )


class SeatResult(BaseModel):
    """Seat status of one leg, as streamed in a `seat` event."""

    leg: str = Field(description="Leg key, as in the journey card's `seat_key`")
    status: LegStatus
    preferred_class: str
    classes: list[ClassAvailability] = []
    has_seats: bool | None = Field(
        default=None, description="Preferred class has seats available; null when not checked"
    )
    provider: str | None = Field(default=None, description="mock means sample data, not real")
    authoritative: bool = Field(
        default=True, description="False for providers that only give a forecast (RailRadar)"
    )
    cached: bool = False
    checked_at: datetime | None = None
    booking_opens_on: date | None = None
    message: str | None = None


_NUMBER = re.compile(r"(\d+)")


def classify_status(text: str) -> tuple[SeatKind, int | None]:
    """Reads a provider's status text: `AVAILABLE-0045`, `RAC 12`,
    `GNWL23/WL10`, `REGRET/WL`, `NOT AVAILABLE`."""
    t = " ".join(text.upper().split())
    numbers = [int(n) for n in _NUMBER.findall(t)]
    last = numbers[-1] if numbers else None
    if not t:
        return "unknown", None
    if "REGRET" in t:
        return "regret", None
    if (
        "NOT AVAILABLE" in t
        or "NOT EXIST" in t
        or "DEPARTED" in t
        or "CANCEL" in t
        or t in {"N/A", "NA", "NOSEAT", "NO SEAT"}
    ):
        return "not_available", None
    if "WL" in t or "WAIT" in t:
        return "waitlist", last
    if "RAC" in t:
        return "rac", last
    if "AVAIL" in t or "AVBL" in t or t.isdigit():
        return "available", last
    return "unknown", last


def has_seats(classes: list[ClassAvailability], preferred: str) -> bool | None:
    for c in classes:
        if c.class_code == preferred:
            return c.kind == "available" and (c.count is None or c.count > 0)
    return None


@dataclass(frozen=True)
class LegToCheck:
    """A leg as the service needs it."""

    key: str
    train: str
    category: str
    unreserved: bool
    board: str
    alight: str
    departure: datetime  # IST
