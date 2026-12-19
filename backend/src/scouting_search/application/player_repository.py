from collections.abc import Sequence
from typing import Protocol

from scouting_search.domain.player_profile import PlayerProfile


class PlayerRepository(Protocol):
    def replace_profiles(self, profiles: Sequence[PlayerProfile]) -> None:
        """Makes these the only profiles, at once or not at all. Whatever refers to a profile that
        was there before and still is, stays."""
        ...

    def profiles(self) -> list[PlayerProfile]:
        """All profiles, ordered by player and competition."""
        ...
