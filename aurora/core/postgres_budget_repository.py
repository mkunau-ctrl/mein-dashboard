"""Postgres-Implementierung des Budget-Speichers (Etappe E3, T3).

Gleicher Vertrag wie ``InMemoryBudgetRepository``. ``reserve`` sperrt die
Monatszeile mit ``SELECT … FOR UPDATE``, damit parallele Reservierungen die
Grenze nie überschreiten. Erwartet ``001_schema.sql`` und
``002_budget_erweiterung.sql``.

Pro Operation wird eine kurze Verbindung geöffnet (kein Pooling); das genügt
für Etappe E3. Beträge liegen in Postgres als ``NUMERIC`` in EUR, werden hier
aber ausschließlich über ``Decimal`` in ganze Cent umgerechnet.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

import psycopg
from psycopg.rows import dict_row

from core.budget_repository import (
    Budget,
    ModelCall,
    Reservation,
    ReservationState,
    require_month,
)
from core.money import cents_to_eur

_BUDGET_SPALTEN = "id::text AS id, month, limit_eur, reserved_eur, spent_eur, kill_switch"

_RESERVATION_SPALTEN = """
    r.id::text AS id, b.month, r.task_id::text AS task_id, r.amount_eur,
    r.state, r.created_at, r.settled_at
"""

_MODELLAUFRUF_SPALTEN = """
    id::text AS id, provider, model_id, task_id::text AS task_id,
    agent_run_id::text AS agent_run_id, tokens_in, tokens_out, tokens_cache,
    cost_eur, duration_ms, fallback_reason, task_class, created_at
"""


def _eur_cents(wert: Decimal | int) -> int:
    return int((Decimal(wert) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def _budget_from_row(row: dict) -> Budget:
    return Budget(
        id=row["id"],
        month=row["month"],
        limit_cents=_eur_cents(row["limit_eur"]),
        reserved_cents=_eur_cents(row["reserved_eur"]),
        spent_cents=_eur_cents(row["spent_eur"]),
        kill_switch=row["kill_switch"],
    )


def _reservation_from_row(row: dict) -> Reservation:
    return Reservation(
        id=row["id"],
        month=row["month"],
        task_id=row["task_id"],
        amount_cents=_eur_cents(row["amount_eur"]),
        state=ReservationState(row["state"]),
        created_at=row["created_at"],
        settled_at=row["settled_at"],
    )


def _modellaufruf_from_row(row: dict) -> ModelCall:
    return ModelCall(
        id=row["id"],
        provider=row["provider"],
        model_id=row["model_id"],
        task_id=row["task_id"],
        agent_run_id=row["agent_run_id"],
        tokens_in=row["tokens_in"],
        tokens_out=row["tokens_out"],
        tokens_cache=row["tokens_cache"],
        cost_cents=_eur_cents(row["cost_eur"]),
        duration_ms=row["duration_ms"],
        fallback_reason=row["fallback_reason"],
        task_class=row["task_class"],
        created_at=row["created_at"],
    )


class PostgresBudgetRepository:
    """Speichert Monatsbudgets, Reservierungen und Modellaufrufe in PostgreSQL."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        return psycopg.connect(self._dsn, row_factory=dict_row)

    def close(self) -> None:
        return None

    # -- Budget --------------------------------------------------------
    def get_budget(self, month: date) -> Budget | None:
        require_month(month)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT {_BUDGET_SPALTEN} FROM budgets WHERE month = %s", (month,)
            )
            row = cur.fetchone()
            return _budget_from_row(row) if row else None

    def ensure_budget(self, month: date, limit_cents: int) -> Budget:
        require_month(month)
        if limit_cents < 0:
            raise ValueError("limit_cents darf nicht negativ sein")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO budgets (month, limit_eur) VALUES (%s, %s) "
                "ON CONFLICT (month) DO NOTHING",
                (month, cents_to_eur(limit_cents)),
            )
            cur.execute(
                f"SELECT {_BUDGET_SPALTEN} FROM budgets WHERE month = %s", (month,)
            )
            row = cur.fetchone()
            if row is None:  # pragma: no cover – nur bei inkonsistenter DB möglich
                raise RuntimeError(f"Budget für {month} konnte nicht angelegt werden")
            return _budget_from_row(row)

    def set_kill_switch(self, month: date, value: bool, now: datetime) -> None:
        require_month(month)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE budgets SET kill_switch = %s, updated_at = %s WHERE month = %s",
                (value, now, month),
            )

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
        require_month(month)
        if amount_cents < 0:
            raise ValueError("amount_cents darf nicht negativ sein")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO budgets (month, limit_eur) VALUES (%s, %s) "
                "ON CONFLICT (month) DO NOTHING",
                (month, cents_to_eur(limit_cents)),
            )
            cur.execute(
                f"SELECT {_BUDGET_SPALTEN} FROM budgets WHERE month = %s FOR UPDATE",
                (month,),
            )
            row = cur.fetchone()
            if row is None:  # pragma: no cover
                return None
            budget = _budget_from_row(row)
            if budget.kill_switch:
                return None
            if (
                budget.spent_cents + budget.reserved_cents + amount_cents
                > max_total_cents
            ):
                return None

            cur.execute(
                "UPDATE budgets SET reserved_eur = reserved_eur + %s, updated_at = %s "
                "WHERE id = %s::uuid",
                (cents_to_eur(amount_cents), now, budget.id),
            )
            cur.execute(
                """
                INSERT INTO budget_reservations
                    (budget_id, task_id, amount_eur, state, created_at)
                VALUES (%s::uuid, %s::uuid, %s, 'RESERVED', %s)
                RETURNING id::text AS id
                """,
                (budget.id, task_id, cents_to_eur(amount_cents), now),
            )
            neue_id = cur.fetchone()["id"]
            return Reservation(
                id=neue_id,
                month=month,
                task_id=task_id,
                amount_cents=amount_cents,
                created_at=now,
            )

    def get_reservation(self, reservation_id: str) -> Reservation | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_RESERVATION_SPALTEN}
                FROM budget_reservations r
                JOIN budgets b ON b.id = r.budget_id
                WHERE r.id = %s::uuid
                """,
                (reservation_id,),
            )
            row = cur.fetchone()
            return _reservation_from_row(row) if row else None

    def list_reservations(self, month: date | None = None) -> list[Reservation]:
        with self._connect() as conn, conn.cursor() as cur:
            if month is None:
                cur.execute(
                    f"""
                    SELECT {_RESERVATION_SPALTEN}
                    FROM budget_reservations r
                    JOIN budgets b ON b.id = r.budget_id
                    ORDER BY r.created_at, r.id
                    """
                )
            else:
                require_month(month)
                cur.execute(
                    f"""
                    SELECT {_RESERVATION_SPALTEN}
                    FROM budget_reservations r
                    JOIN budgets b ON b.id = r.budget_id
                    WHERE b.month = %s
                    ORDER BY r.created_at, r.id
                    """,
                    (month,),
                )
            return [_reservation_from_row(row) for row in cur.fetchall()]

    def settle(self, reservation_id: str, actual_cents: int, now: datetime) -> Reservation:
        if actual_cents < 0:
            raise ValueError("actual_cents darf nicht negativ sein")
        with self._connect() as conn, conn.cursor() as cur:
            row = self._lock_reservation(cur, reservation_id)
            reservation = _reservation_from_row(row)
            cur.execute(
                "UPDATE budgets SET reserved_eur = reserved_eur - %s, "
                "spent_eur = spent_eur + %s, updated_at = %s WHERE id = %s::uuid",
                (
                    cents_to_eur(reservation.amount_cents),
                    cents_to_eur(actual_cents),
                    now,
                    row["budget_id"],
                ),
            )
            cur.execute(
                "UPDATE budget_reservations SET state = 'SETTLED', settled_at = %s "
                "WHERE id = %s::uuid",
                (now, reservation_id),
            )
            return Reservation(
                id=reservation.id,
                month=reservation.month,
                task_id=reservation.task_id,
                amount_cents=reservation.amount_cents,
                state=ReservationState.SETTLED,
                created_at=reservation.created_at,
                settled_at=now,
            )

    def release(self, reservation_id: str, now: datetime) -> Reservation:
        with self._connect() as conn, conn.cursor() as cur:
            row = self._lock_reservation(cur, reservation_id)
            reservation = _reservation_from_row(row)
            cur.execute(
                "UPDATE budgets SET reserved_eur = reserved_eur - %s, updated_at = %s "
                "WHERE id = %s::uuid",
                (cents_to_eur(reservation.amount_cents), now, row["budget_id"]),
            )
            cur.execute(
                "UPDATE budget_reservations SET state = 'RELEASED', settled_at = %s "
                "WHERE id = %s::uuid",
                (now, reservation_id),
            )
            return Reservation(
                id=reservation.id,
                month=reservation.month,
                task_id=reservation.task_id,
                amount_cents=reservation.amount_cents,
                state=ReservationState.RELEASED,
                created_at=reservation.created_at,
                settled_at=now,
            )

    def _lock_reservation(self, cur, reservation_id: str) -> dict:
        """Sperrt Budget und Reservierung in fester Reihenfolge (Budget zuerst).

        Liefert die Reservierungszeile inklusive ``budget_id`` und Monat.
        """
        cur.execute(
            "SELECT budget_id::text AS budget_id FROM budget_reservations "
            "WHERE id = %s::uuid",
            (reservation_id,),
        )
        vorhanden = cur.fetchone()
        if vorhanden is None:
            raise KeyError(f"Unbekannte Reservierung: {reservation_id}")
        cur.execute(
            "SELECT month FROM budgets WHERE id = %s::uuid FOR UPDATE",
            (vorhanden["budget_id"],),
        )
        budget_row = cur.fetchone()
        if budget_row is None:  # pragma: no cover – Fremdschlüssel verhindert das
            raise KeyError(f"Unbekannte Reservierung: {reservation_id}")
        cur.execute(
            f"""
            SELECT {_RESERVATION_SPALTEN}, r.budget_id::text AS budget_id
            FROM budget_reservations r
            JOIN budgets b ON b.id = r.budget_id
            WHERE r.id = %s::uuid
            FOR UPDATE OF r
            """,
            (reservation_id,),
        )
        row = cur.fetchone()
        if row is None:  # pragma: no cover
            raise KeyError(f"Unbekannte Reservierung: {reservation_id}")
        if row["state"] != ReservationState.RESERVED.value:
            raise ValueError(f"Reservierung {reservation_id} ist bereits {row['state']}")
        return row

    # -- Modellaufrufe -------------------------------------------------
    def add_model_call(self, call: ModelCall) -> ModelCall:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                INSERT INTO model_calls
                    (provider, model_id, task_id, agent_run_id, tokens_in,
                     tokens_out, tokens_cache, cost_eur, duration_ms,
                     fallback_reason, task_class, created_at)
                VALUES (%s, %s, %s::uuid, %s::uuid, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING {_MODELLAUFRUF_SPALTEN}
                """,
                (
                    call.provider,
                    call.model_id,
                    call.task_id,
                    call.agent_run_id,
                    call.tokens_in,
                    call.tokens_out,
                    call.tokens_cache,
                    cents_to_eur(call.cost_cents),
                    call.duration_ms,
                    call.fallback_reason,
                    call.task_class,
                    call.created_at,
                ),
            )
            row = cur.fetchone()
            if row is None:  # pragma: no cover
                raise RuntimeError("Modellaufruf konnte nicht gespeichert werden")
            return _modellaufruf_from_row(row)

    def list_model_calls(self, task_id: str | None = None) -> list[ModelCall]:
        with self._connect() as conn, conn.cursor() as cur:
            if task_id is None:
                cur.execute(
                    f"SELECT {_MODELLAUFRUF_SPALTEN} FROM model_calls "
                    "ORDER BY created_at, id"
                )
            else:
                cur.execute(
                    f"SELECT {_MODELLAUFRUF_SPALTEN} FROM model_calls "
                    "WHERE task_id::text = %s ORDER BY created_at, id",
                    (task_id,),
                )
            return [_modellaufruf_from_row(row) for row in cur.fetchall()]
