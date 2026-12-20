from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from fastapi import APIRouter, status
from pydantic import BaseModel

from scouting_search.domain.competition import Competition
from scouting_search.domain.player import Position
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.trait import VOCABULARY, Kind, Trait
from scouting_search.infrastructure.player_repository import PostgresPlayerRepository
from scouting_search.presentation.problems import PlainProblem, Source, TraitsProblem, http_error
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
    source: Source
    """Of all passages."""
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
                raise http_error(
                    status.HTTP_404_NOT_FOUND, PlainProblem(code=TraitsProblem.NONE_KNOWN)
                )
            shared = repository.players_sharing_traits(profile)
        return TraitsOfPlayer(
            player=_summary(profile),
            source="synthetic_report",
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
        raise http_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            PlainProblem(code=TraitsProblem.DATABASE_UNAVAILABLE),
        ) from error


def _summary(profile: PlayerProfile) -> PlayerSummary:
    return PlayerSummary(
        player_id=profile.player.id,
        name=profile.player.name,
        clubs=list(profile.clubs),
        position=profile.position,
        competition=profile.competition,
    )
