from scouting_search.application.player_data_source import PlayerDataSource
from scouting_search.application.player_repository import PlayerRepository
from scouting_search.domain.player_profile import build_profiles


def import_profiles(source: PlayerDataSource, repository: PlayerRepository) -> int:
    """Builds the profiles of all eligible players and returns how many there are."""
    profiles = build_profiles(source.appearances())
    if not profiles:
        raise ValueError("The data source contains no player with enough minutes")
    repository.replace_profiles(profiles)
    return len(profiles)
