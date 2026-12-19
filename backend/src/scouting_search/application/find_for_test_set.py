"""Records what the current version of the search finds for the test set."""

from dataclasses import dataclass

from scouting_search.application.embedder import Embedder
from scouting_search.application.language_model import InvalidAnswer, LanguageModel
from scouting_search.application.player_repository import PlayerRepository
from scouting_search.application.search_players import NothingToSearchFor, find_players, interpret
from scouting_search.domain.evaluation import Language
from scouting_search.domain.relevance import BlindQuery, FoundPlayers


@dataclass(frozen=True)
class Finding:
    found: FoundPlayers
    matching: int
    """Players who pass the filters."""


def find_for_query(
    query: BlindQuery,
    language: Language,
    model: LanguageModel,
    embedder: Embedder,
    repository: PlayerRepository,
) -> Finding:
    """Does not ask for rationales, because only the players are judged. If the query cannot be
    interpreted, nobody is found. Passes on LanguageModelUnavailable."""
    try:
        criteria = interpret(query.texts[language], model)
    except NothingToSearchFor as error:
        return Finding(FoundPlayers(query.name, language, (), error.criteria.not_applied), 0)
    except InvalidAnswer:
        return Finding(FoundPlayers(query.name, language, (), ()), 0)
    players = tuple(p.profile.key for p in find_players(criteria, embedder, repository))
    return Finding(
        FoundPlayers(query.name, language, players, criteria.not_applied),
        repository.count_matches(criteria, embedder.name),
    )
