from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Competition(StrEnum):
    BUNDESLIGA = "Bundesliga"
    PREMIER_LEAGUE = "Premier League"
    LA_LIGA = "La Liga"
    SERIE_A = "Serie A"
    LIGUE_1 = "Ligue 1"


@dataclass(frozen=True)
class Season:
    name: str
    reference_date: date


SEASON_2017_18 = Season("2017/18", reference_date=date(2018, 6, 30))
