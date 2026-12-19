from typing import Literal

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from scouting_search.infrastructure import postgres
from scouting_search.presentation.settings import Settings


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    version: str
    database: Literal["ok", "unavailable"]


def health_router(settings: Settings) -> APIRouter:
    router = APIRouter()

    @router.get("/health")
    def health(response: Response) -> Health:
        if postgres.is_ready(settings.database_url):
            return Health(status="ok", version=settings.app_version, database="ok")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Health(status="unavailable", version=settings.app_version, database="unavailable")

    return router
