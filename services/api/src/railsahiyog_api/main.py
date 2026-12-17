"""FastAPI application: health check and journey search (stage 1)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, time
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from railsahiyog_api import __version__, models
from railsahiyog_api.config import Settings, get_settings
from railsahiyog_api.search import JourneySearch, Params, SearchError

log = logging.getLogger(__name__)


def load_search(settings: Settings) -> JourneySearch | None:
    path = settings.timetable_path
    if not path.is_file():
        log.warning("No timetable build at %s; /search will answer 503", path)
        return None
    search = JourneySearch.load(path)
    log.info("Loaded timetable %s (%s trains)", search.version, search.stats["trains"])
    return search


def create_app(settings: Settings | None = None, search: JourneySearch | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if app.state.search is None:
            app.state.search = load_search(settings)
        yield

    app = FastAPI(title="RailSahiyog API", version=__version__, lifespan=lifespan)
    app.state.search = search
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health(request: Request) -> dict[str, str | None]:
        loaded: JourneySearch | None = request.app.state.search
        return {
            "status": "ok",
            "version": __version__,
            "environment": settings.environment,
            "timetable_version": loaded.version if loaded else None,
        }

    @app.get("/search", response_model=models.SearchResponse)
    def search_journeys(
        request: Request,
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
        max_changes: Annotated[int, Query(ge=0, le=4)] = 1,
        max_wait_minutes: Annotated[
            int | None, Query(ge=0, le=24 * 60, description="Longest wait at a change")
        ] = None,
        sort: models.SortOrder = "best",
        limit: Annotated[int, Query(ge=1, le=50)] = 10,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> models.SearchResponse:
        loaded: JourneySearch | None = request.app.state.search
        if loaded is None:
            raise HTTPException(503, "Timetable not loaded; see data/README.md to build it")
        if max_changes > settings.max_changes_allowed:
            raise HTTPException(422, f"At most {settings.max_changes_allowed} change(s) for now")
        params = Params(
            origin=origin,
            destination=destination,
            date=travel_date,
            depart_after=depart_after,
            depart_before=depart_before,
            max_changes=max_changes,
            max_wait_minutes=(
                settings.default_max_wait_minutes if max_wait_minutes is None else max_wait_minutes
            ),
            sort=sort,
            limit=limit,
            offset=offset,
        )
        try:
            return loaded.search(params)
        except SearchError as e:
            raise HTTPException(e.status, e.message) from e

    return app


app = create_app()
