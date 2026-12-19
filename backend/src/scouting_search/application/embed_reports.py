from scouting_search.application.embedder import Embedder
from scouting_search.application.player_repository import PlayerRepository


def embed_reports(embedder: Embedder, repository: PlayerRepository) -> int:
    """Embeds the reports that need it, and returns how many there were."""
    reports = repository.reports_without_embedding(embedder.name)
    for report in reports:
        repository.save_embedding(report, embedder.embed_passage(report.content), embedder.name)
    return len(reports)
