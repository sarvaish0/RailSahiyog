"""FastAPI application: health, journey search, and seat checks streamed with
Server-Sent Events (DECISIONS.md R4-Q2)."""

import logging
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, time
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.sse import EventSourceResponse, ServerSentEvent

from railsahiyog_api import __version__, models
from railsahiyog_api.config import Settings, get_settings
from railsahiyog_api.search import JourneySearch, Params, SearchError
from railsahiyog_api.seats.service import SeatService
from railsahiyog_api.seats.setup import close_seat_service, make_seat_service
from railsahiyog_api.seats.types import LegToCheck

log = logging.getLogger(__name__)

SeatClass = Literal["1A", "2A", "3A", "3E", "SL", "CC", "EC", "2S"]
MAX_LEGS_PER_CHECK = 10


def load_search(settings: Settings) -> JourneySearch | None:
    path = settings.timetable_path
    if not path.is_file():
        log.warning("No timetable build at %s; /search will answer 503", path)
        return None
    search = JourneySearch.load(path)
    log.info("Loaded timetable %s (%s trains)", search.version, search.stats["trains"])
    return search


def annotate(
    response: models.SearchResponse,
    seats: SeatService,
    preferred: str,
    auto_allowed: bool,
    auto_cards: int,
) -> None:
    """Booking state per leg and the seat-check mode per card (R2-Q7, R3-Q3)."""
    response.seats = models.SeatsInfo(
        provider=seats.primary.provider.name,
        sample_data=seats.primary.provider.name == "mock",
        preferred_class=preferred,
        auto_checks=auto_allowed,
    )
    for rank, card in enumerate(response.journeys):
        checkable = False
        for leg in card.legs:
            leg.booking, leg.booking_opens_on = seats.booking(leg.departure, leg.unreserved)
            checkable = checkable or leg.booking == "open"
        if not checkable:
            card.seat_check = "none"
        elif auto_allowed and response.offset == 0 and rank < auto_cards:
            card.seat_check = "auto"
        else:
            card.seat_check = "button"


def auto_legs(search: JourneySearch, response: models.SearchResponse) -> list[LegToCheck]:
    """Legs of the auto-checked cards, those shared by most cards first, then
    by card rank (RESEARCH.md 9.6)."""
    cards = [c for c in response.journeys if c.seat_check == "auto"]
    shared = Counter(leg.seat_key for c in cards for leg in c.legs if leg.booking == "open")
    order: list[tuple[int, int, models.Leg]] = []
    for rank, card in enumerate(cards):
        for leg in card.legs:
            if leg.booking == "open":
                order.append((-shared[leg.seat_key], rank, leg))
    order.sort(key=lambda x: (x[0], x[1]))
    return [search.leg_to_check(leg) for _, _, leg in order]


def create_app(
    settings: Settings | None = None,
    search: JourneySearch | None = None,
    seats: SeatService | None = None,
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if app.state.search is None:
            app.state.search = load_search(settings)
        own_seats = app.state.seats is None
        if own_seats:
            app.state.seats = await make_seat_service(settings)
        yield
        if own_seats:
            await close_seat_service(app.state.seats)

    app = FastAPI(title="RailSahiyog API", version=__version__, lifespan=lifespan)
    app.state.search = search
    app.state.seats = seats
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    # The station list is ~300 KB of JSON; Starlette never compresses SSE.
    app.add_middleware(GZipMiddleware, minimum_size=1024)

    def get_search(request: Request) -> JourneySearch:
        loaded: JourneySearch | None = request.app.state.search
        if loaded is None:
            raise HTTPException(503, "Timetable not loaded; see data/README.md to build it")
        return loaded

    def get_seats(request: Request) -> SeatService:
        service: SeatService | None = request.app.state.seats
        if service is None:
            raise HTTPException(503, "Seat checks are starting up")
        return service

    async def run_search(
        loaded: Annotated[JourneySearch, Depends(get_search)],
        seat_service: Annotated[SeatService, Depends(get_seats)],
        origin: Annotated[
            str, Query(alias="from", min_length=1, description="Station code or city name")
        ],
        destination: Annotated[
            str, Query(alias="to", min_length=1, description="Station code or city name")
        ],
        travel_date: Annotated[date, Query(alias="date", description="Travel date")],
        depart_after: Annotated[
            time | None, Query(description="Leave at or after, HH:MM (default 00:00)")
        ] = None,
        depart_before: Annotated[
            time | None, Query(description="Leave at or before, HH:MM (default 23:59)")
        ] = None,
        max_changes: Annotated[
            int | None, Query(ge=0, le=4, description="Train changes, 0 to 4 (default 1)")
        ] = None,
        max_wait_minutes: Annotated[
            int | None, Query(ge=0, le=24 * 60, description="Longest wait at a change")
        ] = None,
        sort: models.SortOrder = "best",
        reserved_only: Annotated[
            bool, Query(description="Leave out unreserved trains (R1-Q5)")
        ] = False,
        limit: Annotated[int, Query(ge=1, le=50)] = 10,
        offset: Annotated[int, Query(ge=0)] = 0,
        seat_class: Annotated[
            SeatClass | None,
            Query(alias="class", description="Preferred class for seat checks (default 3A)"),
        ] = None,
    ) -> tuple[models.SearchResponse, str]:
        changes = settings.default_max_changes if max_changes is None else max_changes
        if changes > settings.max_changes_allowed:
            raise HTTPException(422, f"At most {settings.max_changes_allowed} change(s)")
        params = Params(
            origin=origin,
            destination=destination,
            date=travel_date,
            depart_after=depart_after,
            depart_before=depart_before,
            max_changes=changes,
            max_wait_minutes=(
                settings.default_max_wait_minutes if max_wait_minutes is None else max_wait_minutes
            ),
            sort=sort,
            reserved_only=reserved_only,
            limit=limit,
            offset=offset,
        )
        try:
            response = loaded.search(params)
        except SearchError as e:
            raise HTTPException(e.status, e.message) from e
        preferred = seat_class or settings.seat_default_class
        auto = await seat_service.auto_allowed()
        annotate(response, seat_service, preferred, auto, settings.seat_auto_cards)
        return response, preferred

    @app.get("/health")
    def health(request: Request) -> dict[str, str | None]:
        loaded: JourneySearch | None = request.app.state.search
        service: SeatService | None = request.app.state.seats
        return {
            "status": "ok",
            "version": __version__,
            "environment": settings.environment,
            "timetable_version": loaded.version if loaded else None,
            "seat_provider": service.primary.provider.name if service else None,
        }

    @app.get("/stations", response_model=models.StationList)
    def stations(
        request: Request,
        response: Response,
        loaded: Annotated[JourneySearch, Depends(get_search)],
    ) -> models.StationList | Response:
        """Every station (code, name, coordinates) and city, for the app's
        station picker and map. Changes only with the timetable build."""
        etag = f'"{loaded.version}"'
        headers = {"ETag": etag, "Cache-Control": "public, max-age=3600"}
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers=headers)
        response.headers.update(headers)
        return loaded.station_list

    @app.get("/search", response_model=models.SearchResponse)
    async def search_journeys(
        result: Annotated[tuple[models.SearchResponse, str], Depends(run_search)],
    ) -> models.SearchResponse:
        """Journey cards, at once. Seat status comes from /search/stream or
        /seats/stream."""
        return result[0]

    @app.get("/search/stream", response_class=EventSourceResponse)
    async def search_stream(
        result: Annotated[tuple[models.SearchResponse, str], Depends(run_search)],
        loaded: Annotated[JourneySearch, Depends(get_search)],
        seat_service: Annotated[SeatService, Depends(get_seats)],
    ) -> AsyncIterator[ServerSentEvent]:
        """Server-Sent Events: `journeys` (the same body as /search) at once,
        then one `seat` event per leg of the cards marked `auto`, then `done`."""
        response, preferred = result
        yield ServerSentEvent(data=response.model_dump(mode="json"), event="journeys")
        checked = 0
        async for seat in seat_service.stream(
            auto_legs(loaded, response), preferred, settings.seat_max_calls_per_search
        ):
            checked += 1
            yield ServerSentEvent(data=seat.model_dump(mode="json"), event="seat")
        yield ServerSentEvent(data={"legs": checked, **await seat_service.status()}, event="done")

    def legs_to_check(
        loaded: Annotated[JourneySearch, Depends(get_search)],
        leg: Annotated[list[str], Query(description="Leg seat_key, repeat for each leg")],
    ) -> list[LegToCheck]:
        if len(leg) > MAX_LEGS_PER_CHECK:
            raise HTTPException(422, f"At most {MAX_LEGS_PER_CHECK} legs per check")
        out = []
        for key in leg:
            found = loaded.leg_from_key(key)
            if found is None:
                raise HTTPException(422, f"Unknown leg {key!r}")
            out.append(found)
        return out

    @app.get("/seats/stream", response_class=EventSourceResponse)
    async def seats_stream(
        legs: Annotated[list[LegToCheck], Depends(legs_to_check)],
        seat_service: Annotated[SeatService, Depends(get_seats)],
        seat_class: Annotated[SeatClass | None, Query(alias="class")] = None,
    ) -> AsyncIterator[ServerSentEvent]:
        """The "Check seats" button: one `seat` event per leg, then `done`.
        Works while budget remains, even after automatic checks have stopped."""
        preferred = seat_class or settings.seat_default_class
        checked = 0
        async for seat in seat_service.stream(legs, preferred, max_calls=None):
            checked += 1
            yield ServerSentEvent(data=seat.model_dump(mode="json"), event="seat")
        yield ServerSentEvent(data={"legs": checked, **await seat_service.status()}, event="done")

    @app.get("/seats/status")
    async def seats_status(
        seat_service: Annotated[SeatService, Depends(get_seats)],
    ) -> dict[str, Any]:
        """Provider, whether results are sample data, and budget left."""
        return await seat_service.status()

    return app


app = create_app()
