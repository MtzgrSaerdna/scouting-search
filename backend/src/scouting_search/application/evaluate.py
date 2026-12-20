"""Measures the search with queries whose results are known beforehand."""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from scouting_search.application.embedder import Embedder
from scouting_search.application.language_model import (
    InvalidAnswer,
    LanguageModel,
    LanguageModelUnavailable,
    Request,
)
from scouting_search.application.player_repository import PlayerRepository
from scouting_search.application.search_players import (
    NothingToSearchFor,
    ShortlistedPlayer,
    find_players,
    interpret,
    interpretation_request,
    justification_request,
    justify,
)
from scouting_search.domain.evaluation import (
    EvaluationQuery,
    ExpectedPlayer,
    FilterComparison,
    Language,
    compare_filters,
    meets_rule,
    passes_filters,
)
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.search_criteria import SearchCriteria
from scouting_search.domain.shortlist import SHORTLIST_LENGTH, MatchingPlayer


def follows_from_rule(query: EvaluationQuery, profiles: Iterable[PlayerProfile]) -> bool:
    """Whether the expected players are exactly those that the rule gives for these profiles."""
    return set(players_by_rule(query, profiles)) == set(query.expected)


def players_by_rule(
    query: EvaluationQuery, profiles: Iterable[PlayerProfile]
) -> list[ExpectedPlayer]:
    return [
        ExpectedPlayer(profile.player.id, profile.competition, profile.player.name)
        for profile in profiles
        if passes_filters(profile, query.criteria) and meets_rule(profile, query.rule)
    ]


@dataclass(frozen=True)
class RankingResult:
    """What the search finds with the criteria of the evaluation set, without a language model."""

    query: EvaluationQuery
    matching: int
    """Players who pass the filters, of whom the shortlist shows the best ten."""
    shortlist: tuple[MatchingPlayer, ...]
    recall: float | None
    """The share of the expected players on the shortlist. None if nobody is expected."""
    recall_by_chance: float | None
    """What a random order would reach on average."""
    recall_by_style: float | None
    """What the same ranking reaches without any statistics in the criteria, and therefore without
    those that the rule uses, too."""


def evaluate_ranking(
    query: EvaluationQuery, embedder: Embedder, repository: PlayerRepository
) -> RankingResult:
    shortlist = find_players(query.criteria, embedder, repository)
    by_style = find_players(replace(query.criteria, wishes=()), embedder, repository)
    matching = len(repository.search(query.criteria, None, embedder.name))
    return RankingResult(
        query,
        matching,
        tuple(shortlist),
        _recall(query, shortlist),
        min(SHORTLIST_LENGTH / matching, 1) if query.expected and matching else None,
        _recall(query, by_style),
    )


@dataclass(frozen=True)
class SearchEvaluation:
    """What one query in one language led to."""

    query: EvaluationQuery
    language: Language
    criteria: SearchCriteria | None
    """None if the language model gave no usable answer. The shortlist is then empty."""
    shortlist: tuple[ShortlistedPlayer, ...]
    problem: str | None = None
    """Why there are no criteria or no rationales."""

    @property
    def filters(self) -> FilterComparison | None:
        return compare_filters(self.query.criteria, self.criteria) if self.criteria else None

    @property
    def not_applied(self) -> tuple[str, ...]:
        return self.criteria.not_applied if self.criteria else ()

    @property
    def wishes_reported(self) -> int:
        return sum(
            wish.is_reported_in(self.not_applied, self.language) for wish in self.query.unsupported
        )

    @property
    def rule_statistics_chosen(self) -> int:
        """With the right level."""
        return len(set(self.query.rule) & set(self.criteria.statistics if self.criteria else ()))

    @property
    def recall(self) -> float | None:
        return _recall(self.query, [shortlisted.player for shortlisted in self.shortlist])


def evaluate_search(
    query: EvaluationQuery,
    language: Language,
    model: LanguageModel,
    embedder: Embedder,
    repository: PlayerRepository,
) -> SearchEvaluation:
    """Does the same as search_players(), but passes on LanguageModelUnavailable, because that says
    nothing about the quality of the search."""
    text = query.texts[language]
    try:
        criteria = interpret(text, model)
    except NothingToSearchFor as error:
        return SearchEvaluation(query, language, error.criteria, ())
    except InvalidAnswer as error:
        return SearchEvaluation(query, language, None, (), str(error))
    players = find_players(criteria, embedder, repository)
    if not players:
        return SearchEvaluation(query, language, criteria, ())
    try:
        shortlist = justify(text, criteria, players, model)
    except InvalidAnswer as error:
        without = tuple(ShortlistedPlayer(player, None, None) for player in players)
        return SearchEvaluation(query, language, criteria, without, str(error))
    return SearchEvaluation(query, language, criteria, shortlist)


def unanswered_requests(
    ranking: RankingResult,
    language: Language,
    saved: LanguageModel,
    embedder: Embedder,
    repository: PlayerRepository,
) -> list[Request[object]]:
    """What evaluate_search() would ask, as far as it is known beforehand.

    The saved model must raise LanguageModelUnavailable for everything that it has no answer to.
    While the interpretation is missing, the criteria of the evaluation set take its place.
    """
    query, text = ranking.query, ranking.query.texts[language]
    requests: list[Request[object]] = []
    try:
        criteria = interpret(text, saved)
        players = find_players(criteria, embedder, repository)
    except LanguageModelUnavailable:
        requests.append(interpretation_request(text))
        criteria, players = query.criteria, list(ranking.shortlist)
    except (NothingToSearchFor, InvalidAnswer):
        return []
    if not players:
        return requests
    try:
        justify(text, criteria, players, saved)
    except LanguageModelUnavailable:
        requests.append(justification_request(text, criteria, players))
    except InvalidAnswer:
        pass
    return requests


@dataclass(frozen=True)
class Share:
    part: int
    total: int

    @property
    def value(self) -> float | None:
        return self.part / self.total if self.total else None


@dataclass(frozen=True)
class Summary:
    """The measures for all searches in one language."""

    queries_with_right_filters: Share
    filters_right: Share
    """Of the filters that should be set."""
    filters_invented: int
    wishes_reported: Share
    rule_statistics_chosen: Share
    recall: float | None
    """The mean over the queries with expected players."""
    empty_shortlists: Share
    """Of those that should be empty."""
    rationales_accepted: Share
    """Of all players on the shortlists. Accepted means that every claim refers to supplied evidence
    and states no number that this evidence does not contain in the same unit. Whether the evidence
    supports the words of the claim is not checked."""
    claims: int
    """In the accepted rationales."""
    rejections: Counter[str]
    """Why players have no rationale."""


def summarize(evaluations: Sequence[SearchEvaluation]) -> Summary:
    filters = [evaluation.filters for evaluation in evaluations]
    recalls = [e.recall for e in evaluations if e.recall is not None]
    empty = [e for e in evaluations if not e.query.expected]
    players = [player for evaluation in evaluations for player in evaluation.shortlist]
    rationales = [player.rationale for player in players if player.rationale]
    return Summary(
        queries_with_right_filters=Share(
            sum(comparison is not None and comparison.all_right for comparison in filters),
            len(evaluations),
        ),
        filters_right=Share(
            sum(len(comparison.right) for comparison in filters if comparison),
            sum(
                len(compare_filters(e.query.criteria, e.query.criteria).right) for e in evaluations
            ),
        ),
        filters_invented=sum(len(comparison.invented) for comparison in filters if comparison),
        wishes_reported=Share(
            sum(evaluation.wishes_reported for evaluation in evaluations),
            sum(len(evaluation.query.unsupported) for evaluation in evaluations),
        ),
        rule_statistics_chosen=Share(
            sum(evaluation.rule_statistics_chosen for evaluation in evaluations),
            sum(len(evaluation.query.rule) for evaluation in evaluations),
        ),
        recall=sum(recalls) / len(recalls) if recalls else None,
        # Without criteria, the shortlist is empty for the wrong reason.
        empty_shortlists=Share(
            sum(e.criteria is not None and not e.shortlist for e in empty), len(empty)
        ),
        rationales_accepted=Share(len(rationales), len(players)),
        claims=sum(len(rationale.claims) for rationale in rationales),
        rejections=Counter(
            str(player.problem or evaluation.problem)
            for evaluation in evaluations
            for player in evaluation.shortlist
            if player.rationale is None
        ),
    )


def same_players(first: SearchEvaluation, second: SearchEvaluation) -> float | None:
    """The share of the players on two shortlists that are on both. None if both are empty."""
    found = [{_key(shortlisted.player) for shortlisted in e.shortlist} for e in (first, second)]
    either = found[0] | found[1]
    return len(found[0] & found[1]) / len(either) if either else None


def _recall(query: EvaluationQuery, shortlist: Iterable[MatchingPlayer]) -> float | None:
    if not query.expected:
        return None
    found = {_key(player) for player in shortlist}
    return sum((e.id, e.competition) in found for e in query.expected) / len(query.expected)


def _key(player: MatchingPlayer) -> tuple[int, str]:
    return player.profile.player.id, player.profile.competition
