"""Reads the Wyscout open dataset: https://doi.org/10.6084/m9.figshare.c.4415000

The comments name the quirks of the files that are easy to get wrong.
"""

import json
import re
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from math import dist
from pathlib import Path
from statistics import median
from typing import Any

from scouting_search.domain.competition import SEASON_2017_18, Competition
from scouting_search.domain.player import Foot, Player, Role
from scouting_search.domain.player_profile import Appearance
from scouting_search.domain.statistics import Action

type JSON = dict[str, Any]

# The archives also contain the World Cup and the European Championship, which are not used.
_FILES = {
    "Germany": Competition.BUNDESLIGA,
    "England": Competition.PREMIER_LEAGUE,
    "Spain": Competition.LA_LIGA,
    "Italy": Competition.SERIE_A,
    "France": Competition.LIGUE_1,
}
_ROLES = {
    "GK": Role.GOALKEEPER,
    "DF": Role.DEFENDER,
    "MD": Role.MIDFIELDER,
    "FW": Role.FORWARD,
}

# Event types
_DUEL, _FOUL, _FREE_KICK, _KEEPER_EXIT, _OTHER, _PASS, _SAVE_ATTEMPT, _SHOT = (
    1,
    2,
    3,
    4,
    7,
    8,
    9,
    10,
)
_TOUCHES = {_DUEL, _OTHER, _PASS, _SAVE_ATTEMPT, _SHOT}
# Subtypes
_AERIAL, _ATTACKING, _DEFENDING = 10, 11, 12
_PROTEST, _SIMULATION, _TIME_WASTING = 24, 25, 26
_FREE_KICK_SHOT, _PENALTY = 33, 35
_ACCELERATION, _CLEARANCE = 70, 71
_CROSS, _HIGH_PASS, _LAUNCH = 80, 83, 84
# Tags
_GOAL, _ASSIST, _KEY_PASS = 101, 301, 302
_DRIBBLE_LEFT, _DRIBBLE_RIGHT, _LOST, _WON = 503, 504, 701, 703
_THROUGH_BALL, _INTERCEPTION, _SLIDING_TACKLE, _ACCURATE, _DANGEROUS_LOSS = (
    901,
    1401,
    1601,
    1801,
    2001,
)

# Coordinates are percentages of the pitch, seen from the acting team: it attacks towards x = 100,
# and y = 0 is its left touchline.
_PITCH_METRES = (105, 68)
_GOAL_CENTRE = (105.0, 34.0)


class WyscoutOpenDataset:
    """A directory with players.json, teams.json, matches.zip and events.zip, as downloaded."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def appearances(self) -> Iterator[Appearance]:
        people = {
            raw["wyId"]: (_player(raw), _ROLES[raw["role"]["code2"]])
            for raw in json.loads((self._directory / "players.json").read_bytes())
        }
        clubs = {
            raw["wyId"]: _text(raw["name"])
            for raw in json.loads((self._directory / "teams.json").read_bytes())
        }
        # One competition at a time, because its events take more than 1 GB of memory.
        for name, competition in _FILES.items():
            activities = _activities(self._read("events", name))
            for match in sorted(self._read("matches", name), key=lambda match: match["dateutc"]):
                for team in match["teamsData"].values():
                    for player_id, minutes in _minutes(team["formation"]).items():
                        player, role = people[player_id]
                        activity = activities[match["wyId"], player_id]
                        yield Appearance(
                            player=player,
                            role=role,
                            club=clubs[team["teamId"]],
                            competition=competition,
                            season=SEASON_2017_18,
                            minutes=minutes,
                            actions=activity.actions,
                            touches=len(activity.sides),
                            lateral_position=median(activity.sides) if activity.sides else None,
                        )

    def _read(self, kind: str, name: str) -> list[JSON]:
        with zipfile.ZipFile(self._directory / f"{kind}.zip") as archive:
            records: list[JSON] = json.loads(archive.read(f"{kind}_{name}.json"))
        return records


def _text(raw: str) -> str:
    """Non-ASCII characters are escaped twice, so parsing the JSON leaves "\\u00e9" in the text."""
    decoded = re.sub(r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match[1], 16)), raw)
    return " ".join(decoded.replace("\u00ad", "").split())


def _player(raw: JSON) -> Player:
    return Player(
        id=raw["wyId"],
        name=_text(raw["shortName"]),
        full_name=_text(f"{raw['firstName']} {raw['lastName']}"),
        birth_date=date.fromisoformat(raw["birthDate"]),
        nationality=_text(raw["passportArea"]["name"]),
        foot=Foot(raw["foot"]) if raw["foot"] not in ("", "null") else None,
        height_cm=raw["height"] or None,
    )


def _minutes(formation: JSON) -> dict[int, int]:
    """Minutes by player, where a full match is 90: stoppage time is not counted."""
    entered = {member["playerId"]: 0 for member in formation["lineup"]}
    left: dict[int, int] = {}
    substitutions = formation["substitutions"]
    # Without substitutions, the field is the text "null".
    for substitution in substitutions if isinstance(substitutions, list) else []:
        left[substitution["playerOut"]] = substitution["minute"]
        # 0 means that the player left and nobody came on.
        if substitution["playerIn"]:
            entered[substitution["playerIn"]] = substitution["minute"]
    for member in (*formation["lineup"], *formation["bench"]):
        # The minute of the card, which can also be a second yellow one.
        if red_card := int(member["redCards"]):
            player_id = member["playerId"]
            left[player_id] = min(red_card, left.get(player_id, 90))
    return {
        player_id: max(0, min(left.get(player_id, 90), 90) - min(minute, 90))
        for player_id, minute in entered.items()
    }


@dataclass
class _Activity:
    """What a player did in one match."""

    actions: Counter[Action] = field(default_factory=Counter)
    sides: list[float] = field(default_factory=list)
    """Where across the pitch the player touched the ball."""


def _activities(events: list[JSON]) -> dict[tuple[int, int], _Activity]:
    activities: dict[tuple[int, int], _Activity] = defaultdict(_Activity)
    for event in events:
        # Events without a player carry the player 0, which is never looked up.
        activity = activities[event["matchId"], event["playerId"]]
        activity.actions.update(_actions(event))
        start = event["positions"][0]
        # (0, 0) means that the position is unknown.
        if event["eventId"] in _TOUCHES and (start["x"], start["y"]) != (0, 0):
            activity.sides.append(start["y"])
    return activities


def _actions(event: JSON) -> Iterator[Action]:
    kind, subtype = event["eventId"], event["subEventId"]
    tags = {tag["id"] for tag in event["tags"]}
    accurate = _ACCURATE in tags

    if kind == _PASS:
        yield Action.PASSES
        if accurate:
            yield Action.ACCURATE_PASSES
            if _is_progressive(event["positions"]):
                yield Action.PROGRESSIVE_PASSES
        if subtype == _CROSS:
            yield Action.CROSSES
            if accurate:
                yield Action.ACCURATE_CROSSES
        if subtype in (_HIGH_PASS, _LAUNCH):
            yield Action.LONG_PASSES
            if accurate:
                yield Action.ACCURATE_LONG_PASSES
        if _THROUGH_BALL in tags:
            yield Action.THROUGH_BALLS
    elif kind == _DUEL:
        yield from _duel(subtype, tags)
    elif kind == _SHOT or (kind == _FREE_KICK and subtype in (_FREE_KICK_SHOT, _PENALTY)):
        yield Action.SHOTS
        if accurate:
            yield Action.SHOTS_ON_TARGET
        if _GOAL in tags:
            yield Action.GOALS
    elif kind == _SAVE_ATTEMPT:
        # The goal tag appears here as well, on the goalkeeper who conceded.
        yield Action.GOALS_CONCEDED if _GOAL in tags else Action.SAVES
    elif kind == _KEEPER_EXIT:
        yield Action.GOALKEEPER_EXITS
    elif kind == _FOUL and subtype not in (_PROTEST, _SIMULATION, _TIME_WASTING):
        yield Action.FOULS
    elif subtype == _ACCELERATION:
        yield Action.ACCELERATIONS
    elif subtype == _CLEARANCE:
        yield Action.CLEARANCES

    # These occur on several types of event.
    if _ASSIST in tags:
        yield Action.ASSISTS
    if _KEY_PASS in tags:
        yield Action.KEY_PASSES
    if _INTERCEPTION in tags:
        yield Action.INTERCEPTIONS
    if _SLIDING_TACKLE in tags:
        yield Action.SLIDING_TACKLES
    if _DANGEROUS_LOSS in tags:
        yield Action.DANGEROUS_LOSSES


def _duel(subtype: int, tags: set[int]) -> Iterator[Action]:
    if subtype == _AERIAL:
        duel, won, lost = Action.AERIAL_DUELS, Action.AERIAL_DUELS_WON, Action.AERIAL_DUELS_LOST
    elif subtype == _DEFENDING:
        duel = Action.DEFENSIVE_DUELS
        won, lost = Action.DEFENSIVE_DUELS_WON, Action.DEFENSIVE_DUELS_LOST
    elif subtype == _ATTACKING and tags & {_DRIBBLE_LEFT, _DRIBBLE_RIGHT}:
        duel, won, lost = Action.DRIBBLES, Action.DRIBBLES_WON, Action.DRIBBLES_LOST
    else:
        return
    yield duel
    if _WON in tags:
        yield won
    if _LOST in tags:
        yield lost


def _is_progressive(positions: list[dict[str, float]]) -> bool:
    """Whether a pass gains 30 m towards the goal in the own half, 15 m when it crosses the halfway
    line, or 10 m in the opponent's half. This is the definition from the Wyscout glossary."""
    if len(positions) < 2:
        return False
    start, end = positions
    if start["x"] >= 50:
        required = 10
    elif end["x"] >= 50:
        required = 15
    else:
        required = 30
    return _metres_to_goal(start) - _metres_to_goal(end) >= required


def _metres_to_goal(position: dict[str, float]) -> float:
    length, width = _PITCH_METRES
    return dist((position["x"] * length / 100, position["y"] * width / 100), _GOAL_CENTRE)
