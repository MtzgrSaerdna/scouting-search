from datetime import UTC, date, datetime
from decimal import Decimal

import psycopg

from scouting_search.application.language_model import (
    Answer,
    BudgetSpent,
    InvalidAnswer,
    LanguageModel,
    LanguageModelUnavailable,
    Request,
)

EUR_PER_USD = Decimal(1)
"""Costs are in US dollars, the budget is in euros. Deliberately not the current rate, at which a
dollar is worth less: this way, the budget is never exceeded unless the dollar rises above a euro.
Taxes are not included."""


class BudgetedLanguageModel:
    """Asks another language model, as long as that cannot exceed the budget of the day (in UTC).

    The spending is kept in Postgres, so it survives restarts and is shared by all requests. The
    highest cost of a request is added before it is sent, and corrected afterwards. If the process
    dies in between, the highest cost stays.
    """

    def __init__(self, model: LanguageModel, database_url: str, daily_budget_eur: Decimal) -> None:
        self._model = model
        self._database_url = database_url
        self._budget = daily_budget_eur

    @property
    def name(self) -> str:
        return self._model.name

    def highest_cost(self, request: Request[object]) -> Decimal:
        return self._model.highest_cost(request)

    def ask[T](self, request: Request[T]) -> Answer[T]:
        """Also raises BudgetSpent."""
        today = datetime.now(UTC).date()
        reserved = self._model.highest_cost(request)
        self._reserve(today, reserved)
        try:
            answer = self._model.ask(request)
        except InvalidAnswer as error:
            self._correct(today, error.usage.cost_usd - reserved)
            raise
        except LanguageModelUnavailable as error:
            if not error.possibly_billed:
                self._correct(today, -reserved)
            raise
        self._correct(today, answer.usage.cost_usd - reserved)
        return answer

    def _reserve(self, day: date, cost_usd: Decimal) -> None:
        cost = cost_usd * EUR_PER_USD
        with psycopg.connect(self._database_url) as connection:
            # One statement that locks the row, so that simultaneous requests wait for each other.
            reserved = (
                cost <= self._budget
                and connection.execute(
                    """
                INSERT INTO language_model_spending AS spending VALUES (%(day)s, %(cost)s)
                ON CONFLICT (day) DO UPDATE SET spent_eur = spending.spent_eur + %(cost)s
                WHERE spending.spent_eur + %(cost)s <= %(budget)s
                RETURNING 1
                """,
                    {"day": day, "cost": cost, "budget": self._budget},
                ).fetchone()
            )
        if not reserved:
            raise BudgetSpent(f"The daily budget of €{self._budget} is spent")

    def _correct(self, day: date, difference_usd: Decimal) -> None:
        with psycopg.connect(self._database_url) as connection:
            connection.execute(
                "UPDATE language_model_spending SET spent_eur = spent_eur + %s WHERE day = %s",
                (difference_usd * EUR_PER_USD, day),
            )
