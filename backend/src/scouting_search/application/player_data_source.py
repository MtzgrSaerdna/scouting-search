from collections.abc import Iterator
from typing import Protocol

from scouting_search.domain.player_profile import Appearance


class PlayerDataSource(Protocol):
    def appearances(self) -> Iterator[Appearance]:
        """All appearances, with those of a player in chronological order."""
        ...
