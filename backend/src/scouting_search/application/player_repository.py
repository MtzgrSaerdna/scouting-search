from collections.abc import Mapping, Sequence
from typing import Protocol

from scouting_search.application.embedder import Vector
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.search_criteria import SearchCriteria
from scouting_search.domain.shortlist import MatchingPlayer
from scouting_search.domain.synthetic_report import SyntheticReport
from scouting_search.domain.trait import PlayerTraits, Trait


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

    def has_searchable_reports(self, embedder: str) -> bool:
        """Whether search() can find anyone at all."""
        ...

    def search(
        self, criteria: SearchCriteria, style: Vector | None, embedder: str
    ) -> list[MatchingPlayer]:
        """Everyone who passes the filters and has a current report that the embedder of this name
        has embedded, in no particular order."""
        ...

    def count_matches(self, criteria: SearchCriteria, embedder: str) -> int:
        """How many search() finds."""
        ...

    def reports_without_traits(self) -> list[SyntheticReport]:
        """The current reports whose traits have not been extracted yet."""
        ...

    def save_traits(self, traits: PlayerTraits) -> None:
        """Replaces the traits of a saved report."""
        ...

    def current_traits(self) -> list[PlayerTraits]:
        """What was extracted from the current reports, ordered by player and competition. Traits of
        a report that has been replaced since are left out."""
        ...

    def players_sharing_traits(self, profile: PlayerProfile) -> Mapping[Trait, list[PlayerProfile]]:
        """For each trait of the profile, the profiles of other players with the same trait. Those
        in the same position come first."""
        ...
