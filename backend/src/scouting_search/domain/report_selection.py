"""Which player profiles get a synthetic report. Only those players are searchable in the MVP."""

from collections import defaultdict
from collections.abc import Iterable
from hashlib import sha256
from itertools import count

from scouting_search.domain.competition import Competition
from scouting_search.domain.player import Position
from scouting_search.domain.player_profile import PlayerProfile

REPORT_COUNT = 200


def select_for_reports(
    profiles: Iterable[PlayerProfile], wanted: int = REPORT_COUNT
) -> list[PlayerProfile]:
    """Spreads the reports evenly over positions and competitions.

    Within a position and competition, the choice is arbitrary but always the same. It starts with
    the profiles that must have a report, which are included even if that exceeds an even share. Any
    beginning of the result is itself spread over the positions.
    """
    groups: dict[tuple[Competition, Position], list[PlayerProfile]] = defaultdict(list)
    for profile in profiles:
        groups[profile.competition, profile.position].append(profile)
    queues = [
        sorted(groups[competition, position], key=lambda p: (not _is_required(p), shuffled(p)))
        for competition in Competition
        for position in Position
    ]

    selected: list[PlayerProfile] = []
    required = sum(_is_required(profile) for queue in queues for profile in queue)
    for rank in count():
        next_profiles = [queue[rank] for queue in queues if rank < len(queue)]
        if not next_profiles:
            break
        for profile in next_profiles:
            if _is_required(profile):
                required -= 1
                selected.append(profile)
            elif len(selected) + required < wanted:
                selected.append(profile)
    return selected


def _is_required(profile: PlayerProfile) -> bool:
    """The example query of the specification asks for a left-back under 23."""
    return profile.position is Position.LEFT_BACK and profile.age < 23


def shuffled(profile: PlayerProfile) -> str:
    """Sorts profiles in an order that has nothing to do with the player and never changes."""
    key = f"{profile.player.id}/{profile.competition}/{profile.season.name}"
    return sha256(key.encode()).hexdigest()
