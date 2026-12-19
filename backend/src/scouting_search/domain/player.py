from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Foot(StrEnum):
    LEFT = "left"
    RIGHT = "right"
    BOTH = "both"


class Role(StrEnum):
    """The coarse position that a data source knows."""

    GOALKEEPER = "goalkeeper"
    DEFENDER = "defender"
    MIDFIELDER = "midfielder"
    FORWARD = "forward"


class Position(StrEnum):
    """The position that players are filtered by and compared within."""

    GOALKEEPER = "goalkeeper"
    LEFT_BACK = "left_back"
    RIGHT_BACK = "right_back"
    CENTRE_BACK = "centre_back"
    MIDFIELDER = "midfielder"
    FORWARD = "forward"


@dataclass(frozen=True)
class Player:
    id: int
    name: str
    """The usual short form, such as "M. Neuer". Not unique."""
    full_name: str
    birth_date: date
    nationality: str
    foot: Foot | None
    height_cm: int | None

    def age_on(self, day: date) -> int:
        had_birthday = (day.month, day.day) >= (self.birth_date.month, self.birth_date.day)
        return day.year - self.birth_date.year - (0 if had_birthday else 1)
