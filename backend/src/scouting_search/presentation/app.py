from fastapi import FastAPI

from scouting_search.application.embedder import Embedder
from scouting_search.application.language_model import LanguageModel
from scouting_search.presentation.health import health_router
from scouting_search.presentation.search import search_router
from scouting_search.presentation.settings import Settings
from scouting_search.presentation.traits import traits_router


def create_app(
    settings: Settings | None = None,
    language_model: LanguageModel | None = None,
    embedder: Embedder | None = None,
) -> FastAPI:
    """Wires the application together. Without settings, reads them from the environment. Tests
    replace the language model and the embedder; by default, the settings decide."""
    settings = settings or Settings()
    app = FastAPI(
        title="Scouting Search",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.include_router(health_router(settings), prefix="/api")
    app.include_router(search_router(settings, language_model, embedder), prefix="/api")
    app.include_router(traits_router(settings), prefix="/api")
    return app
