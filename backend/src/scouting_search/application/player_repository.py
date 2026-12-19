from collections.abc import Sequence
from typing import Protocol

from scouting_search.application.embedder import Vector
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.synthetic_report import SyntheticReport


class PlayerRepository(Protocol):
    def replace_profiles(self, profiles: Sequence[PlayerProfile]) -> None:
        """Makes these the only profiles, at once or not at all. Whatever refers to a profile that
        was there before and still is, stays."""
        ...

    def profiles(self) -> list[PlayerProfile]:
        """All profiles, ordered by player and competition."""
        ...

    def save_report(self, report: SyntheticReport) -> None:
        """Replaces any report about the same profile, together with its embedding."""
        ...

    def current_reports(self) -> list[SyntheticReport]:
        """The reports whose profile has not changed since, ordered by player and competition. The
        others contradict the profile, so they must not be used."""
        ...

    def reports_without_embedding(self, embedder: str) -> list[SyntheticReport]:
        """The current reports that the embedder of this name has not embedded yet."""
        ...

    def save_embedding(self, report: SyntheticReport, vector: Vector, embedder: str) -> None:
        """Replaces the embedding of a saved report."""
        ...
