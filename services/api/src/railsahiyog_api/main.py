"""FastAPI application. Search endpoints arrive in stage 1."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from railsahiyog_api import __version__
from railsahiyog_api.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="RailSahiyog API", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__, "environment": settings.environment}

    return app


app = create_app()
