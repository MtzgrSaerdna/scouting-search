from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

import psycopg
from psycopg.rows import DictRow, dict_row
from psycopg.types.json import Jsonb

from scouting_search.application.embedder import Vector
from scouting_search.domain.competition import SEASON_2017_18, Competition
from scouting_search.domain.player import Foot, Player, Position
from scouting_search.domain.player_profile import PlayerProfile
from scouting_search.domain.search_criteria import SearchCriteria
from scouting_search.domain.shortlist import Candidate
from scouting_search.domain.statistics import Action, Statistic, StatisticValue
from scouting_search.domain.synthetic_report import Passage, SyntheticReport

_SEASONS = {season.name: season for season in (SEASON_2017_18,)}


class PostgresPlayerRepository:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def replace_profiles(self, profiles: Sequence[PlayerProfile]) -> None:
        rows = [_to_row(profile) for profile in profiles]
        with psycopg.connect(self._database_url) as connection, connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO player (id, name, full_name, birth_date, nationality, foot, height_cm)
                VALUES (%(player_id)s, %(name)s, %(full_name)s, %(birth_date)s, %(nationality)s,
                        %(foot)s, %(height_cm)s)
                ON CONFLICT (id) DO UPDATE SET
                    (name, full_name, birth_date, nationality, foot, height_cm) =
                    (excluded.name, excluded.full_name, excluded.birth_date, excluded.nationality,
                     excluded.foot, excluded.height_cm)
                """,
                rows,
            )
            cursor.executemany(
                """
                INSERT INTO player_profile (player_id, competition, season, clubs, position,
                    position_share, age, minutes, matches, totals, statistics)
                VALUES (%(player_id)s, %(competition)s, %(season)s, %(clubs)s, %(position)s,
                    %(position_share)s, %(age)s, %(minutes)s, %(matches)s, %(totals)s,
                    %(statistics)s)
                ON CONFLICT (player_id, competition, season) DO UPDATE SET
                    (clubs, position, position_share, age, minutes, matches, totals, statistics) =
                    (excluded.clubs, excluded.position, excluded.position_share, excluded.age,
                     excluded.minutes, excluded.matches, excluded.totals, excluded.statistics)
                """,
                rows,
            )
            cursor.execute(
                """
                DELETE FROM player_profile WHERE (player_id, competition, season) NOT IN (
                    SELECT * FROM unnest(%s::bigint[], %s::text[], %s::text[])
                )
                """,
                [[row[key] for row in rows] for key in ("player_id", "competition", "season")],
            )
            cursor.execute(
                "DELETE FROM player WHERE id NOT IN (SELECT player_id FROM player_profile)"
            )

    def profiles(self) -> list[PlayerProfile]:
        with psycopg.connect(self._database_url, row_factory=dict_row) as connection:
            rows = connection.execute(
                """
                SELECT * FROM player JOIN player_profile ON player_id = id
                ORDER BY player_id, competition, season
                """
            )
            return [_from_row(row) for row in rows]

    def save_report(self, report: SyntheticReport) -> None:
        profile = _to_row(report.profile)
        row = {
            **{key: profile[key] for key in ("player_id", "competition", "season")},
            "basis": Jsonb(
                {key: profile[key] for key in ("position", "minutes", "matches")}
                | {"statistics": profile["statistics"].obj}
            ),
            "passages": Jsonb([asdict(passage) for passage in report.passages]),
            "model": report.model,
            "cost_usd": report.cost_usd,
        }
        with psycopg.connect(self._database_url) as connection:
            connection.execute(
                """
                INSERT INTO synthetic_report
                    (player_id, competition, season, basis, passages, model, cost_usd)
                VALUES (%(player_id)s, %(competition)s, %(season)s, %(basis)s, %(passages)s,
                        %(model)s, %(cost_usd)s)
                ON CONFLICT (player_id, competition, season) DO UPDATE SET
                    (basis, passages, model, cost_usd, created_at, embedding, embedding_model) =
                    (excluded.basis, excluded.passages, excluded.model, excluded.cost_usd,
                     excluded.created_at, NULL, NULL)
                """,
                row,
            )

    def current_reports(self) -> list[SyntheticReport]:
        return [_report_from_row(row) for row in self._current_report_rows()]

    def reports_without_embedding(self, embedder: str) -> list[SyntheticReport]:
        return [
            _report_from_row(row)
            for row in self._current_report_rows()
            if row["embedding_model"] != embedder
        ]

    def save_embedding(self, report: SyntheticReport, vector: Vector, embedder: str) -> None:
        profile = report.profile
        with psycopg.connect(self._database_url) as connection:
            connection.execute(
                """
                UPDATE synthetic_report SET embedding = %s::vector, embedding_model = %s
                WHERE (player_id, competition, season) = (%s, %s, %s)
                """,
                (
                    str(list(vector)),
                    embedder,
                    profile.player.id,
                    profile.competition,
                    profile.season.name,
                ),
            )

    def has_searchable_reports(self, embedder: str) -> bool:
        with psycopg.connect(self._database_url) as connection:
            found = connection.execute(
                "SELECT 1 FROM current_synthetic_report WHERE embedding_model = %s LIMIT 1",
                [embedder],
            ).fetchone()
        return found is not None

    def search(
        self, criteria: SearchCriteria, style: Vector | None, embedder: str
    ) -> list[Candidate]:
        with psycopg.connect(self._database_url, row_factory=dict_row) as connection:
            rows = connection.execute(
                """
                SELECT *, 1 - (embedding <=> %(style)s::vector) AS similarity
                FROM current_synthetic_report
                JOIN player_profile USING (player_id, competition, season)
                JOIN player ON player_id = id
                WHERE embedding IS NOT NULL AND embedding_model = %(embedder)s
                    AND (%(positions)s::text[] = '{}' OR position = ANY(%(positions)s))
                    AND (%(competitions)s::text[] = '{}' OR competition = ANY(%(competitions)s))
                    AND (%(feet)s::text[] = '{}' OR foot = ANY(%(feet)s))
                    AND (%(min_age)s::numeric IS NULL OR age >= %(min_age)s)
                    AND (%(max_age)s::numeric IS NULL OR age <= %(max_age)s)
                    AND (%(min_height_cm)s::numeric IS NULL OR height_cm >= %(min_height_cm)s)
                    AND (%(max_height_cm)s::numeric IS NULL OR height_cm <= %(max_height_cm)s)
                    AND (%(min_minutes)s::numeric IS NULL OR minutes >= %(min_minutes)s)
                    AND (%(max_minutes)s::numeric IS NULL OR minutes <= %(max_minutes)s)
                """,
                {
                    "style": None if style is None else str(list(style)),
                    "embedder": embedder,
                    "positions": [str(position) for position in criteria.positions],
                    "competitions": [str(competition) for competition in criteria.competitions],
                    "feet": [str(foot) for foot in criteria.feet],
                    "min_age": criteria.min_age,
                    "max_age": criteria.max_age,
                    "min_height_cm": criteria.min_height_cm,
                    "max_height_cm": criteria.max_height_cm,
                    "min_minutes": criteria.min_minutes,
                    "max_minutes": criteria.max_minutes,
                },
            )
            return [Candidate(_report_from_row(row), row["similarity"]) for row in rows]

    def _current_report_rows(self) -> list[DictRow]:
        with psycopg.connect(self._database_url, row_factory=dict_row) as connection:
            return connection.execute(
                """
                SELECT * FROM current_synthetic_report
                JOIN player_profile USING (player_id, competition, season)
                JOIN player ON player_id = id
                ORDER BY player_id, competition, season
                """
            ).fetchall()


def _to_row(profile: PlayerProfile) -> dict[str, Any]:
    player = profile.player
    return {
        "player_id": player.id,
        "name": player.name,
        "full_name": player.full_name,
        "birth_date": player.birth_date,
        "nationality": player.nationality,
        "foot": player.foot,
        "height_cm": player.height_cm,
        "competition": profile.competition,
        "season": profile.season.name,
        "clubs": list(profile.clubs),
        "position": profile.position,
        "position_share": profile.position_share,
        "age": profile.age,
        "minutes": profile.minutes,
        "matches": profile.matches,
        "totals": Jsonb(profile.totals),
        "statistics": Jsonb({name: asdict(value) for name, value in profile.statistics.items()}),
    }


def _from_row(row: DictRow) -> PlayerProfile:
    return PlayerProfile(
        player=Player(
            id=row["id"],
            name=row["name"],
            full_name=row["full_name"],
            birth_date=row["birth_date"],
            nationality=row["nationality"],
            foot=Foot(row["foot"]) if row["foot"] else None,
            height_cm=row["height_cm"],
        ),
        competition=Competition(row["competition"]),
        season=_SEASONS[row["season"]],
        clubs=tuple(row["clubs"]),
        position=Position(row["position"]),
        position_share=row["position_share"],
        age=row["age"],
        minutes=row["minutes"],
        matches=row["matches"],
        totals={Action(name): total for name, total in row["totals"].items()},
        statistics={
            Statistic(name): StatisticValue(**value) for name, value in row["statistics"].items()
        },
    )


def _report_from_row(row: DictRow) -> SyntheticReport:
    return SyntheticReport(
        profile=_from_row(row),
        passages=tuple(
            Passage(passage["text"], tuple(Statistic(name) for name in passage["statistics"]))
            for passage in row["passages"]
        ),
        model=row["model"],
        cost_usd=row["cost_usd"],
    )
