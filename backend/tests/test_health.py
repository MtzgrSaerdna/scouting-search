from fastapi.testclient import TestClient

from scouting_search.presentation.app import create_app
from scouting_search.presentation.settings import Settings


def test_reports_ok_and_the_running_version_when_the_database_is_ready(database_url: str) -> None:
    client = TestClient(create_app(Settings(database_url=database_url, app_version="abc123")))

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "abc123", "database": "ok"}


def test_reports_unavailable_when_the_database_cannot_be_reached() -> None:
    nothing_listens_here = "postgresql://scouting:secret@127.0.0.1:1/scouting"
    client = TestClient(create_app(Settings(database_url=nothing_listens_here)))

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "version": "development",
        "database": "unavailable",
    }
