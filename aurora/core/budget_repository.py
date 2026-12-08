"""Budget-Speicher: Schnittstelle und In-Memory-Implementierung (Etappe E3, T2).

Entspricht den Tabellen ``budgets``, ``budget_reservations`` und (ab T3)
``model_calls``. Alle Beträge sind ganze Cent (``int``). Die
Postgres-Implementierung steht in ``core/postgres_budget_repository.py`` und
erfüllt denselben Vertrag; ``reserve`` ist dort atomar.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol, runtime_checkable

from core.money import cents_to_eur


def utc_now() -> datetime:
    return datetime.now(UTC)


def month_start(zeit: datetime) -> date:
    """Erster Kalendertag des Monats, in dem ``zeit`` liegt – Grenze UTC."""
    if zeit.tzinfo is None:
        zeit = zeit.replace(tzinfo=UTC)
    else:
        zeit = zeit.astimezone(UTC)
    return date(zeit.year, zeit.month, 1)


def require_month(month: date) -> date:
    if month.day != 1:
        raise ValueError(f"month muss der erste Kalendertag sein, nicht {month}")
    return month


class ReservationState(StrEnum):
    RESERVED = "RESERVED"
    SETTLED = "SETTLED"
    RELEASED = "RELEASED"


@dataclass(frozen=True, slots=True)
class Budget:
    """Monatsbudget (Tabelle ``budgets``)."""

    id: str
    month: date
    limit_cents: int
    reserved_cents: int = 0
    spent_cents: int = 0
    kill_switch: bool = False


@dataclass(frozen=True, slots=True)
class Reservation:
    """Reservierung (Tabelle ``budget_reservations``)."""

    id: str
    month: date
    task_id: str | None
    amount_cents: int
    state: ReservationState = ReservationState.RESERVED
    created_at: datetime = field(default_factory=utc_now)
    settled_at: datetime | None = None

    @property
    def amount_eur(self) -> Decimal:
        return cents_to_eur(self.amount_cents)


@dataclass(frozen=True, slots=True)
class ModelCall:
    """Ein Modellaufruf (Tabelle ``model_calls``), Kosten in ganzen Cent."""

    provider: str
    model_id: str | None = None
    task_id: str | None = None
    agent_run_id: str | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    tokens_cache: int = 0
    cost_cents: int = 0
    duration_ms: int | None = None
    fallback_reason: str | None = None
    task_class: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    id: str | None = None


@runtime_checkable
class BudgetRepository(Protocol):
    """Speicher-Schnittstelle für Monatsbudgets und Reservierungen."""

    def get_budget(self, month: date) -> Budget | None: ...

    def ensure_budget(self, month: date, limit_cents: int) -> Budget:
        """Liefert das Monatsbudget und legt es mit ``limit_cents`` an, falls nötig."""

    def reserve(
        self,
        *,
        month: date,
        limit_cents: int,
        task_id: str | None,
        amount_cents: int,
        max_total_cents: int,
        now: datetime,
    ) -> Reservation | None:
        """Reserviert atomar. ``None`` heißt: ``spent + reserved + amount``
        überschritte ``max_total_cents`` (oder der Kill-Switch ist aktiv)."""

    def get_reservation(self, reservation_id: str) -> Reservation | None: ...

    def list_reservations(self, month: date | None = None) -> list[Reservation]: ...

    def settle(self, reservation_id: str, actual_cents: int, now: datetime) -> Reservation:
        """Abrechnung: Reservierung wird frei, die tatsächlichen Kosten zählen."""

    def release(self, reservation_id: str, now: datetime) -> Reservation:
        """Gibt eine nicht verbrauchte Reservierung frei."""

    def set_kill_switch(self, month: date, value: bool, now: datetime) -> None: ...

    def add_model_call(self, call: ModelCall) -> ModelCall: ...

    def list_model_calls(self, task_id: str | None = None) -> list[ModelCall]: ...


class InMemoryBudgetRepository:
    """Threadsichere In-Memory-Variante (Tests, kleine Läufe)."""

    def __init__(self) -> None:
        self._budgets: dict[date, Budget] = {}
        self._reservations: dict[str, Reservation] = {}
        self._model_calls: list[ModelCall] = []
        self._lock = threading.RLock()

    # -- Budget --------------------------------------------------------
    def get_budget(self, month: date) -> Budget | None:
        with self._lock:
            return self._budgets.get(month)

    def ensure_budget(self, month: date, limit_cents: int) -> Budget:
        require_month(month)
        if limit_cents < 0:
            raise ValueError("limit_cents darf nicht negativ sein")
        with self._lock:
            vorhanden = self._budgets.get(month)
            if vorhanden is not None:
                return vorhanden
            budget = Budget(
                id=str(uuid.uuid4()), month=month, limit_cents=limit_cents
            )
            self._budgets[month] = budget
            return budget

    def set_kill_switch(self, month: date, value: bool, now: datetime) -> None:
        require_month(month)
        with self._lock:
            budget = self._budgets.get(month)
            if budget is None:
                return
            self._budgets[month] = replace(budget, kill_switch=value)

    # -- Modellaufrufe -------------------------------------------------
    def add_model_call(self, call: ModelCall) -> ModelCall:
        with self._lock:
            gespeichert = replace(call, id=str(uuid.uuid4()))
            self._model_calls.append(gespeichert)
            return gespeichert

    def list_model_calls(self, task_id: str | None = None) -> list[ModelCall]:
        with self._lock:
            aufrufe = list(self._model_calls)
        if task_id is not None:
            aufrufe = [aufruf for aufruf in aufrufe if aufruf.task_id == task_id]
        return sorted(aufrufe, key=lambda aufruf: (aufruf.created_at, aufruf.id or ""))

    # -- Reservierungen ------------------------------------------------
    def reserve(
        self,
        *,
        month: date,
        limit_cents: int,
        task_id: str | None,
        amount_cents: int,
        max_total_cents: int,
        now: datetime,
    ) -> Reservation | None:
        if amount_cents < 0:
            raise ValueError("amount_cents darf nicht negativ sein")
        with self._lock:
            budget = self.ensure_budget(month, limit_cents)
            if budget.kill_switch:
                return None
            if budget.spent_cents + budget.reserved_cents + amount_cents > max_total_cents:
                return None
            reservation = Reservation(
                id=str(uuid.uuid4()),
                month=month,
                task_id=task_id,
                amount_cents=amount_cents,
                created_at=now,
            )
            self._reservations[reservation.id] = reservation
            self._budgets[month] = replace(
                budget, reserved_cents=budget.reserved_cents + amount_cents
            )
            return reservation

    def get_reservation(self, reservation_id: str) -> Reservation | None:
        with self._lock:
            return self._reservations.get(reservation_id)

    def list_reservations(self, month: date | None = None) -> list[Reservation]:
        with self._lock:
            alle = list(self._reservations.values())
        if month is None:
            return sorted(alle, key=lambda res: (res.created_at, res.id))
        return sorted(
            (res for res in alle if res.month == month),
            key=lambda res: (res.created_at, res.id),
        )

    def settle(self, reservation_id: str, actual_cents: int, now: datetime) -> Reservation:
        if actual_cents < 0:
            raise ValueError("actual_cents darf nicht negativ sein")
        with self._lock:
            reservation = self._require_open(reservation_id)
            budget = self._budgets[reservation.month]
            abgerechnet = replace(
                reservation, state=ReservationState.SETTLED, settled_at=now
            )
            self._reservations[reservation_id] = abgerechnet
            self._budgets[reservation.month] = replace(
                budget,
                reserved_cents=budget.reserved_cents - reservation.amount_cents,
                spent_cents=budget.spent_cents + actual_cents,
            )
            return abgerechnet

    def release(self, reservation_id: str, now: datetime) -> Reservation:
        with self._lock:
            reservation = self._require_open(reservation_id)
            budget = self._budgets[reservation.month]
            freigegeben = replace(
                reservation, state=ReservationState.RELEASED, settled_at=now
            )
            self._reservations[reservation_id] = freigegeben
            self._budgets[reservation.month] = replace(
                budget, reserved_cents=budget.reserved_cents - reservation.amount_cents
            )
            return freigegeben

    def _require_open(self, reservation_id: str) -> Reservation:
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            raise KeyError(f"Unbekannte Reservierung: {reservation_id}")
        if reservation.state is not ReservationState.RESERVED:
            raise ValueError(
                f"Reservierung {reservation_id} ist bereits {reservation.state.value}"
            )
        return reservation
