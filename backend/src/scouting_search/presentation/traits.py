from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from scouting_search.domain.competition import Competition
from scouting_search.domain.player import Position
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.synthetic_report import SYNTHETIC_LABEL
from scouting_search.domain.trait import VOCABULARY, Kind, Trait
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.presentation.settings import Settings


class PlayerSummary(BaseModel):
    """Player and competition identify a profile. Names are not unique, so show the clubs too."""

    player_id: int
    name: str
    clubs: list[str]
    position: Position
    competition: Competition


class TraitWithEvidence(BaseModel):
    name: Trait
    kind: Kind
    passage: str
    """Show it together with the source."""
    shared_by: list[PlayerSummary]


class TraitsOfPlayer(BaseModel):
    player: PlayerSummary
    source: str
    """Says that the passages are synthetic."""
    traits: list[TraitWithEvidence]


def traits_router(settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/traits")
    repository = PostgresPlayerRepository(settings.database_url)

    @router.get("")
    def players_with_known_traits() -> list[PlayerSummary]:
        with _database_required():
            return [_summary(traits.report.profile) for traits in repository.current_traits()]

    @router.get("/{player_id}/{competition}")
    def traits_of_player(player_id: int, competition: Competition) -> TraitsOfPlayer:
        with _database_required():
            for traits in repository.current_traits():
                profile = traits.report.profile
                if (profile.player.id, profile.competition) == (player_id, competition):
                    break
            else:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "No traits are known")
            shared = repository.players_sharing_traits(profile)
        return TraitsOfPlayer(
            player=_summary(profile),
            source=SYNTHETIC_LABEL,
            traits=[
                TraitWithEvidence(
                    name=found.trait,
                    kind=VOCABULARY[found.trait].kind,
                    passage=traits.evidence(found).text,
                    shared_by=[_summary(other) for other in shared.get(found.trait, [])],
                )
                for found in traits.traits
            ],
        )

    return router


@contextmanager
def _database_required() -> Iterator[None]:
    try:
        yield
    except psycopg.OperationalError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The database is unavailable"
        ) from error


def _summary(profile: PlayerProfile) -> PlayerSummary:
    return PlayerSummary(
        player_id=profile.player.id,
        name=profile.player.name,
        clubs=list(profile.clubs),
        position=profile.position,
        competition=profile.competition,
    )
