from fastapi import FastAPI

from scouting_search.presentation.health import health_router
from scouting_search.presentation.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Wires the application together. Without settings, reads them from the environment."""
    settings = settings or Settings()
    app = FastAPI(
        title="Scouting Search",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.include_router(health_router(settings), prefix="/api")
    return app
