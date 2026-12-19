from dataclasses import dataclass, field, replace
from decimal import Decimal

import psycopg
import pytest
from profiles import profile

from scouting_search.application.embed_reports import embed_reports
from scouting_search.application.embedder import Vector
from scouting_search.domain.synthetic_report import SYNTHETIC_LABEL, Passage, SyntheticReport
from scouting_search.infrastructure.onnx_embedder import OnnxEmbedder
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository

REPORT = SyntheticReport(
    profile(1), (Passage("First.", ()), Passage("Second.", ())), "fake", Decimal(0)
)


@dataclass
class FakeEmbedder:
    name: str = "fake"
    texts: list[str] = field(default_factory=list)

    def embed_query(self, text: str) -> Vector:
        raise NotImplementedError

    def embed_passage(self, text: str) -> Vector:
        self.texts.append(text)
        return [1.0] + [0.0] * 383


@pytest.fixture
def repository(migrated_database_url: str) -> PostgresPlayerRepository:
    repository = PostgresPlayerRepository(migrated_database_url)
    repository.replace_profiles([profile(1), profile(2)])
    repository.save_report(REPORT)
    return repository


def test_each_report_is_embedded_once_and_without_its_label(
    repository: PostgresPlayerRepository,
) -> None:
    embedder = FakeEmbedder()

    assert embed_reports(embedder, repository) == 1
    assert embed_reports(embedder, repository) == 0

    (text,) = embedder.texts
    assert "First." in text
    assert "Second." in text
    assert SYNTHETIC_LABEL not in text


def test_a_new_report_and_a_new_model_need_new_embeddings(
    repository: PostgresPlayerRepository,
) -> None:
    embed_reports(FakeEmbedder(), repository)

    repository.save_report(replace(REPORT, passages=(Passage("Third.", ()),)))

    assert embed_reports(FakeEmbedder(), repository) == 1
    assert embed_reports(FakeEmbedder(name="other"), repository) == 1


def test_reports_can_be_searched_by_meaning(
    repository: PostgresPlayerRepository, migrated_database_url: str, embedder: OnnxEmbedder
) -> None:
    crosser = Passage("He crosses the ball from the left far more often than others.", ())
    keeper = Passage("The goalkeeper saves most shots on target.", ())
    repository.save_report(replace(REPORT, passages=(crosser,)))
    repository.save_report(replace(REPORT, profile=profile(2), passages=(keeper,)))
    embed_reports(embedder, repository)

    with psycopg.connect(migrated_database_url) as connection:
        closest = connection.execute(
            "SELECT player_id FROM current_synthetic_report ORDER BY embedding <=> %s::vector",
            [str(embedder.embed_query("reliable shot-stopper"))],
        ).fetchall()

    assert closest == [(2,), (1,)]
