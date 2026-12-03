"""Budget-Manager mit Schwellen und Kill-Switch (Etappe E3, T2).

Regeln (Vorgaben des Chefs, Beträge in EUR):

* Monatsbudget 25, gilt je **Kalendermonat nach UTC**.
* 15 – Warnung, 20 – nicht dringende Aufrufe werden gedrosselt (Fehler
  ``BudgetThrottledError``), 22 – neue bezahlte Aufrufe standardmäßig
  gesperrt (nur ``dringend=True`` darf weiter), 25 – harter Kill-Switch.
* Die letzten 3 EUR sind Sicherheitsreserve: automatische Reservierungen
  dürfen sie nicht verbrauchen, nur ausdrücklich dringende.
* Reservieren ist atomar; parallele Aufrufe überschreiten die Grenze nie.

``float`` wird überall abgelehnt, intern wird in ganzen Cent gerechnet.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from core.budget_repository import (
    Budget,
    BudgetRepository,
    Reservation,
    month_start,
    utc_now,
)
from core.money import cents_to_eur, eur_to_cents


class BudgetLevel(StrEnum):
    OK = "OK"
    WARNUNG = "WARNUNG"
    DROSSELN = "DROSSELN"
    GESPERRT = "GESPERRT"
    KILL_SWITCH = "KILL_SWITCH"


class BudgetError(Exception):
    """Oberklasse aller Budget-Ablehnungen."""


class BudgetBlockedError(BudgetError):
    """Neue bezahlte Aufrufe sind gesperrt (Schwelle 22 oder Reserve)."""


class BudgetThrottledError(BudgetError):
    """Nicht dringender Aufruf wird gedrosselt (Schwelle 20)."""


class BudgetKillSwitchError(BudgetBlockedError):
    """Harter Kill-Switch (Schwelle 25) – keine Ausnahmen."""


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    month: date
    limit_cents: int
    spent_cents: int
    reserved_cents: int
    safety_reserve_cents: int
    available_cents: int
    level: BudgetLevel
    kill_switch: bool
    warn_cents: int
    throttle_cents: int
    block_cents: int
    kill_cents: int


class BudgetManager:
    """Setzt die Budgetregeln über einem ``BudgetRepository`` durch."""

    def __init__(
        self,
        store: BudgetRepository,
        *,
        limit_eur: Decimal | str | int = Decimal("25"),
        safety_reserve_eur: Decimal | str | int = Decimal("3"),
        warn_eur: Decimal | str | int = Decimal("15"),
        throttle_eur: Decimal | str | int = Decimal("20"),
        block_eur: Decimal | str | int = Decimal("22"),
        kill_eur: Decimal | str | int = Decimal("25"),
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._store = store
        self._limit_cents = eur_to_cents(limit_eur, feld="limit_eur")
        self._safety_cents = eur_to_cents(safety_reserve_eur, feld="safety_reserve_eur")
        self._warn_cents = eur_to_cents(warn_eur, feld="warn_eur")
        self._throttle_cents = eur_to_cents(throttle_eur, feld="throttle_eur")
        self._block_cents = eur_to_cents(block_eur, feld="block_eur")
        self._kill_cents = eur_to_cents(kill_eur, feld="kill_eur")
        self._clock = clock
        if not 0 <= self._warn_cents <= self._throttle_cents:
            raise ValueError("Schwellen müssen aufsteigend sein: warn <= throttle")
        if not self._throttle_cents <= self._block_cents <= self._kill_cents:
            raise ValueError("Schwellen müssen aufsteigend sein: throttle <= block <= kill")
        if self._safety_cents < 0:
            raise ValueError("Sicherheitsreserve darf nicht negativ sein")
        if self._limit_cents <= 0:
            raise ValueError("Monatsbudget muss größer als null sein")

    # -- Zustand -------------------------------------------------------
    def status(self, now: datetime | None = None) -> BudgetStatus:
        zeit = now or self._clock()
        month = month_start(zeit)
        budget = self._store.ensure_budget(month, self._limit_cents)
        return self._status_from(budget)

    def _status_from(self, budget: Budget) -> BudgetStatus:
        belegt = budget.spent_cents + budget.reserved_cents
        if budget.kill_switch or belegt >= self._kill_cents:
            level = BudgetLevel.KILL_SWITCH
        elif belegt >= self._block_cents:
            level = BudgetLevel.GESPERRT
        elif belegt >= self._throttle_cents:
            level = BudgetLevel.DROSSELN
        elif belegt >= self._warn_cents:
            level = BudgetLevel.WARNUNG
        else:
            level = BudgetLevel.OK
        verfuegbar = max(
            0, budget.limit_cents - belegt - self._safety_cents
        )
        return BudgetStatus(
            month=budget.month,
            limit_cents=budget.limit_cents,
            spent_cents=budget.spent_cents,
            reserved_cents=budget.reserved_cents,
            safety_reserve_cents=self._safety_cents,
            available_cents=verfuegbar,
            level=level,
            kill_switch=budget.kill_switch or belegt >= self._kill_cents,
            warn_cents=self._warn_cents,
            throttle_cents=self._throttle_cents,
            block_cents=self._block_cents,
            kill_cents=self._kill_cents,
        )

    # -- Reservieren ---------------------------------------------------
    def reserve(
        self,
        task_id: str | None,
        max_cost_eur: Decimal | str | int,
        *,
        dringend: bool = False,
        now: datetime | None = None,
    ) -> Reservation:
        """Reserviert bis zu ``max_cost_eur`` atomar.

        ``dringend=True`` ist die ausdrückliche Freigabe, die Schwellen 20/22
        zu übergehen und die 3-EUR-Sicherheitsreserve anzutasten; das harte
        Limit (25) und der Kill-Switch gelten immer.
        """
        betrag = eur_to_cents(max_cost_eur, feld="max_cost_eur")
        if betrag < 0:
            raise ValueError("max_cost_eur darf nicht negativ sein")
        zeit = now or self._clock()
        month = month_start(zeit)
        budget = self._store.ensure_budget(month, self._limit_cents)
        aktuell = self._status_from(budget)

        if aktuell.level is BudgetLevel.KILL_SWITCH:
            self._store.set_kill_switch(month, True, zeit)
            raise BudgetKillSwitchError(
                f"Kill-Switch aktiv: {cents_to_eur(aktuell.spent_cents)} EUR ausgegeben"
            )
        if aktuell.level is BudgetLevel.GESPERRT and not dringend:
            raise BudgetBlockedError(
                f"Bezahlte Aufrufe ab {cents_to_eur(self._block_cents)} EUR gesperrt"
            )
        if aktuell.level is BudgetLevel.DROSSELN and not dringend:
            raise BudgetThrottledError(
                f"Nicht dringende Aufrufe ab {cents_to_eur(self._throttle_cents)} EUR gedrosselt"
            )

        max_total = self._limit_cents if dringend else max(
            0, self._limit_cents - self._safety_cents
        )
        reservation = self._store.reserve(
            month=month,
            limit_cents=self._limit_cents,
            task_id=task_id,
            amount_cents=betrag,
            max_total_cents=max_total,
            now=zeit,
        )
        if reservation is None:
            aktuell = self._status_from(self._store.ensure_budget(month, self._limit_cents))
            if aktuell.level is BudgetLevel.KILL_SWITCH:
                self._store.set_kill_switch(month, True, zeit)
                raise BudgetKillSwitchError("Kill-Switch aktiv")
            raise BudgetBlockedError(
                f"Reservierung von {cents_to_eur(betrag)} EUR passt nicht mehr ins Budget"
            )
        return reservation

    # -- Abschließen ---------------------------------------------------
    def settle(
        self,
        reservation: Reservation,
        actual_cost_eur: Decimal | str | int,
        *,
        now: datetime | None = None,
    ) -> Reservation:
        """Bucht die tatsächlichen Kosten und gibt die Reservierung frei.

        Überschreitet ``actual_cost_eur`` die Reservierung, werden die
        tatsächlichen Kosten trotzdem vollständig gebucht (das Geld ist
        ausgegeben); ein Überziehen löst den Kill-Switch aus.
        """
        actual = eur_to_cents(actual_cost_eur, feld="actual_cost_eur")
        if actual < 0:
            raise ValueError("actual_cost_eur darf nicht negativ sein")
        zeit = now or self._clock()
        ergebnis = self._store.settle(reservation.id, actual, zeit)
        budget = self._store.get_budget(ergebnis.month)
        if budget is not None and (
            budget.spent_cents + budget.reserved_cents >= self._kill_cents
        ):
            self._store.set_kill_switch(ergebnis.month, True, zeit)
        return ergebnis

    def release(
        self, reservation: Reservation, *, now: datetime | None = None
    ) -> Reservation:
        """Gibt eine Reservierung frei, ohne Kosten zu buchen."""
        return self._store.release(reservation.id, now or self._clock())
