"""Writes small datasets in the format of the Wyscout open dataset."""

import json
import zipfile
from pathlib import Path
from typing import Any

JSON = dict[str, Any]

LEAGUES = {"Germany": 426, "England": 364, "Spain": 795, "Italy": 524, "France": 412}
ROLES = {"GK": "Goalkeeper", "DF": "Defender", "MD": "Midfielder", "FW": "Forward"}


def player(player_id: int, role: str = "DF", **fields: Any) -> JSON:
    return {
        "wyId": player_id,
        "firstName": "First",
        "middleName": "",
        "lastName": f"Last{player_id}",
        "shortName": f"F. Last{player_id}",
        "birthDate": "1995-07-01",
        "passportArea": {"name": "Germany", "id": "276", "alpha3code": "DEU"},
        "role": {"code2": role, "code3": "XXX", "name": ROLES[role]},
        "foot": "left",
        "height": 180,
        "weight": 75,
        "currentTeamId": "null",
        **fields,
    }


def team(team_id: int, name: str) -> JSON:
    return {"wyId": team_id, "name": name, "officialName": name, "type": "club"}


def squad_member(player_id: int, red_card_minute: int = 0) -> JSON:
    return {
        "playerId": player_id,
        "goals": "null",
        "ownGoals": "0",
        "yellowCards": "0",
        "redCards": str(red_card_minute),
    }


def substitution(minute: int, player_in: int, player_out: int) -> JSON:
    return {"minute": minute, "playerIn": player_in, "playerOut": player_out}


def match(
    match_id: int,
    team_id: int,
    lineup: list[JSON],
    bench: list[JSON] | None = None,
    substitutions: list[JSON] | str = "null",
    date: str = "2018-05-12 13:30:00",
) -> JSON:
    """A match seen from one team. The other team has no players."""

    def side(team_id: int, formation: JSON) -> JSON:
        return {"teamId": team_id, "formation": formation}

    nobody = {"lineup": [], "bench": [], "substitutions": "null"}
    formation = {"lineup": lineup, "bench": bench or [], "substitutions": substitutions}
    return {
        "wyId": match_id,
        "dateutc": date,
        "teamsData": {str(team_id): side(team_id, formation), "999": side(999, nobody)},
    }


def event(
    match_id: int,
    player_id: int,
    event_id: int,
    sub_event_id: int | str,
    *tags: int,
    start: tuple[int, int] = (50, 50),
    end: tuple[int, int] | None = (50, 50),
) -> JSON:
    return {
        "matchId": match_id,
        "playerId": player_id,
        "eventId": event_id,
        "subEventId": sub_event_id,
        "tags": [{"id": tag} for tag in tags],
        "positions": [{"x": x, "y": y} for x, y in (start, end or start)][: 2 if end else 1],
    }


def write_dataset(
    directory: Path,
    players: list[JSON],
    teams: list[JSON],
    matches: dict[str, list[JSON]],
    events: dict[str, list[JSON]],
) -> Path:
    """Matches and events are given by league. Leagues without any are written as empty."""
    (directory / "players.json").write_text(_dump(players))
    (directory / "teams.json").write_text(_dump(teams))
    for kind, content in (("matches", matches), ("events", events)):
        with zipfile.ZipFile(directory / f"{kind}.zip", "w") as archive:
            for league in LEAGUES:
                archive.writestr(f"{kind}_{league}.json", _dump(content.get(league, [])))
    return directory


def _dump(records: list[JSON]) -> str:
    """The dataset escapes non-ASCII characters twice, so they are still escaped after parsing."""
    return json.dumps(json.loads(json.dumps(records).replace("\\u", "\\\\u")))
