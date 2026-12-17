"""Type stubs for the RailSahiyog search core (Rust, PyO3). See src/lib.rs."""

from typing import Any

MAX_CHANGES: int
MAX_WAIT_MINUTES: int

class Timetable:
    def __init__(
        self,
        version: str,
        stations: list[tuple[str, str, float | None, float | None]],
        trains: list[tuple[str, str, str, int, int, int, list[tuple[int, int, int]]]],
        transfers: list[tuple[int, int, int]],
    ) -> None: ...
    @property
    def version(self) -> str: ...
    @property
    def station_count(self) -> int: ...
    @property
    def train_count(self) -> int: ...
    def station_index(self, code: str) -> int | None: ...
    def search(
        self,
        sources: list[int],
        targets: list[int],
        date: int,
        depart_after: int = 0,
        depart_before: int = 1439,
        max_changes: int = 1,
        max_wait_minutes: int = 360,
        sort: str = "best",
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...
