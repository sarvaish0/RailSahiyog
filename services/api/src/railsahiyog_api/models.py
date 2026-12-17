"""Response shapes of the search API. Times are India Standard Time (+05:30)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

SortOrder = Literal["best", "fastest", "fewest_changes", "shortest_wait"]


class StationRef(BaseModel):
    code: str
    name: str


class Place(BaseModel):
    kind: Literal["station", "city"]
    name: str
    stations: list[StationRef]


class Leg(BaseModel):
    train: str = Field(description="Train number")
    train_name: str
    category: str = Field(description="Derived from the train name, e.g. rajdhani, memu")
    unreserved: bool = Field(description="Unreserved train: no seat check (R1-Q5)")
    train_start_date: date = Field(description="Day the train left its origin")
    board: StationRef
    alight: StationRef
    departure: datetime
    arrival: datetime
    duration_minutes: int


class Change(BaseModel):
    alight_at: StationRef
    board_at: StationRef
    cross_station: bool = Field(description="Change between two stations of the same city")
    transfer_minutes: int = Field(description="Time allowed to get between the stations")
    transfer_checked: bool = Field(
        description="False when the transfer time is the 90 min default, not checked by hand"
    )
    arrival: datetime
    departure: datetime
    wait_minutes: int
    tight: bool = Field(description="Under 30 min spare at the change (R1-Q9)")


class ChangePoint(BaseModel):
    recommended: Change
    alternatives: list[Change] = Field(description="Other places to change between these trains")


class Journey(BaseModel):
    departure: datetime
    arrival: datetime
    duration_minutes: int
    changes: int
    total_wait_minutes: int
    tight_connections: int
    legs: list[Leg]
    change_points: list[ChangePoint]


class SearchResponse(BaseModel):
    timetable_version: str
    attribution: str
    origin: Place
    destination: Place
    date: date
    depart_after: str
    depart_before: str
    max_changes: int
    max_wait_minutes: int
    sort: SortOrder
    total: int = Field(description="Journey cards found; page with offset and limit")
    offset: int
    journeys: list[Journey]
